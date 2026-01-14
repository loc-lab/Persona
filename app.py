"""
Persona Knowledge Base Application
A platform for managing macro economic researcher personas, their knowledge bases,
and facilitating cross-checking and debates between multiple analysts.
"""
import os
import json
from datetime import datetime
from functools import wraps

from flask import Flask, request, jsonify, render_template, redirect, url_for, flash
from werkzeug.utils import secure_filename

from config import config
from models import db, Persona, Document, KnowledgeChunk, Debate, DebateParticipant, DebateMessage


def create_app(config_name='default'):
    """Application factory"""
    app = Flask(__name__)
    app.config.from_object(config[config_name])

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Initialize extensions
    db.init_app(app)

    with app.app_context():
        db.create_all()

    return app


app = create_app(os.getenv('FLASK_ENV', 'development'))


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def get_services():
    """Lazy load services to avoid import issues"""
    from services.pdf_processor import PDFProcessor
    from services.gemini_service import GeminiService
    from services.debate_service import DebateService

    pdf_processor = PDFProcessor(
        chunk_size=app.config['CHUNK_SIZE'],
        chunk_overlap=app.config['CHUNK_OVERLAP']
    )
    gemini_service = GeminiService()
    debate_service = DebateService(gemini_service)

    return pdf_processor, gemini_service, debate_service


# =============================================================================
# WEB UI ROUTES
# =============================================================================

@app.route('/')
def index():
    """Main dashboard"""
    personas = Persona.query.order_by(Persona.name).all()
    recent_debates = Debate.query.order_by(Debate.created_at.desc()).limit(5).all()

    return render_template('index.html',
                           personas=personas,
                           recent_debates=recent_debates)


@app.route('/personas')
def personas_list():
    """List all personas"""
    personas = Persona.query.order_by(Persona.name).all()
    return render_template('personas.html', personas=personas)


@app.route('/persona/<int:persona_id>')
def persona_detail(persona_id):
    """View persona details"""
    persona = Persona.query.get_or_404(persona_id)
    documents = Document.query.filter_by(persona_id=persona_id).order_by(Document.import_date.desc()).all()
    return render_template('persona_detail.html', persona=persona, documents=documents)


@app.route('/debates')
def debates_list():
    """List all debates"""
    debates = Debate.query.order_by(Debate.created_at.desc()).all()
    personas = Persona.query.order_by(Persona.name).all()
    return render_template('debates.html', debates=debates, personas=personas)


@app.route('/debate/<int:debate_id>')
def debate_detail(debate_id):
    """View debate details"""
    debate = Debate.query.get_or_404(debate_id)
    return render_template('debate_detail.html', debate=debate)


# =============================================================================
# API ROUTES - PERSONAS
# =============================================================================

@app.route('/api/personas', methods=['GET'])
def api_get_personas():
    """Get all personas"""
    personas = Persona.query.order_by(Persona.name).all()
    return jsonify([p.to_dict() for p in personas])


@app.route('/api/personas', methods=['POST'])
def api_create_persona():
    """Create a new persona"""
    data = request.get_json()

    if not data or not data.get('name'):
        return jsonify({'error': 'Name is required'}), 400

    persona = Persona(
        name=data['name'],
        description=data.get('description'),
        specialty=data.get('specialty'),
        source_url=data.get('source_url'),
        avatar_color=data.get('avatar_color', '#3B82F6')
    )

    db.session.add(persona)
    db.session.commit()

    return jsonify(persona.to_dict()), 201


@app.route('/api/personas/<int:persona_id>', methods=['GET'])
def api_get_persona(persona_id):
    """Get a specific persona"""
    persona = Persona.query.get_or_404(persona_id)
    return jsonify(persona.to_dict())


@app.route('/api/personas/<int:persona_id>', methods=['PUT'])
def api_update_persona(persona_id):
    """Update a persona"""
    persona = Persona.query.get_or_404(persona_id)
    data = request.get_json()

    if data.get('name'):
        persona.name = data['name']
    if 'description' in data:
        persona.description = data['description']
    if 'specialty' in data:
        persona.specialty = data['specialty']
    if 'source_url' in data:
        persona.source_url = data['source_url']
    if 'avatar_color' in data:
        persona.avatar_color = data['avatar_color']

    db.session.commit()
    return jsonify(persona.to_dict())


@app.route('/api/personas/<int:persona_id>', methods=['DELETE'])
def api_delete_persona(persona_id):
    """Delete a persona and all associated data"""
    persona = Persona.query.get_or_404(persona_id)
    db.session.delete(persona)
    db.session.commit()
    return jsonify({'message': 'Persona deleted successfully'})


# =============================================================================
# API ROUTES - DOCUMENTS & KNOWLEDGE
# =============================================================================

@app.route('/api/personas/<int:persona_id>/upload', methods=['POST'])
def api_upload_document(persona_id):
    """Upload and process a PDF document for a persona"""
    persona = Persona.query.get_or_404(persona_id)

    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': 'Only PDF files are allowed'}), 400

    # Save file
    original_filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{persona_id}_{timestamp}_{original_filename}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(file_path)

    # Create document record
    document = Document(
        persona_id=persona_id,
        filename=filename,
        original_filename=original_filename,
        file_path=file_path
    )
    db.session.add(document)
    db.session.flush()

    # Process PDF
    try:
        pdf_processor, _, _ = get_services()
        result = pdf_processor.process_pdf(file_path)

        # Update document metadata
        document.file_size = result['file_size']
        document.page_count = result['page_count']
        document.title = result['metadata'].get('title') or original_filename
        document.author = result['metadata'].get('author')
        if result['metadata'].get('creation_date'):
            document.publish_date = result['metadata']['creation_date'].date()
        document.processed = True

        # Create knowledge chunks
        for chunk_data in result['chunks']:
            chunk = KnowledgeChunk(
                persona_id=persona_id,
                document_id=document.id,
                content=chunk_data['content'],
                chunk_index=chunk_data['chunk_index'],
                page_number=chunk_data.get('page_number'),
                topic=', '.join(chunk_data.get('topics', [])[:3]),
                keywords=chunk_data.get('keywords', '')
            )
            db.session.add(chunk)

        db.session.commit()

        return jsonify({
            'message': 'Document processed successfully',
            'document': document.to_dict(),
            'chunks_created': len(result['chunks']),
            'topics_found': result['topics']
        }), 201

    except Exception as e:
        document.processing_error = str(e)
        db.session.commit()
        return jsonify({'error': f'Error processing PDF: {str(e)}'}), 500


@app.route('/api/personas/<int:persona_id>/documents', methods=['GET'])
def api_get_documents(persona_id):
    """Get all documents for a persona"""
    Persona.query.get_or_404(persona_id)
    documents = Document.query.filter_by(persona_id=persona_id).order_by(Document.import_date.desc()).all()
    return jsonify([d.to_dict() for d in documents])


@app.route('/api/personas/<int:persona_id>/knowledge', methods=['GET'])
def api_get_knowledge(persona_id):
    """Get knowledge chunks for a persona, optionally filtered by topic"""
    Persona.query.get_or_404(persona_id)

    topic = request.args.get('topic')
    limit = request.args.get('limit', 20, type=int)

    query = KnowledgeChunk.query.filter_by(persona_id=persona_id)

    if topic:
        query = query.filter(
            KnowledgeChunk.keywords.ilike(f'%{topic}%') |
            KnowledgeChunk.topic.ilike(f'%{topic}%') |
            KnowledgeChunk.content.ilike(f'%{topic}%')
        )

    chunks = query.order_by(KnowledgeChunk.created_at.desc()).limit(limit).all()
    return jsonify([c.to_dict() for c in chunks])


@app.route('/api/documents/<int:document_id>', methods=['DELETE'])
def api_delete_document(document_id):
    """Delete a document and its knowledge chunks"""
    document = Document.query.get_or_404(document_id)

    # Delete file if exists
    if document.file_path and os.path.exists(document.file_path):
        os.remove(document.file_path)

    db.session.delete(document)
    db.session.commit()

    return jsonify({'message': 'Document deleted successfully'})


# =============================================================================
# API ROUTES - ASK PERSONA
# =============================================================================

@app.route('/api/personas/<int:persona_id>/ask', methods=['POST'])
def api_ask_persona(persona_id):
    """Ask a question to a specific persona"""
    persona = Persona.query.get_or_404(persona_id)
    data = request.get_json()

    if not data or not data.get('question'):
        return jsonify({'error': 'Question is required'}), 400

    question = data['question']
    use_search = data.get('use_search', True)

    _, gemini_service, debate_service = get_services()

    # Get relevant knowledge
    knowledge = debate_service.get_persona_knowledge(persona_id, question)

    # Generate response
    response = gemini_service.generate_persona_response(
        persona_name=persona.name,
        persona_description=persona.description or '',
        persona_specialty=persona.specialty or '',
        knowledge_context=knowledge,
        prompt=question,
        use_search=use_search
    )

    return jsonify({
        'persona': persona.to_dict(),
        'question': question,
        'answer': response['text'],
        'grounded': response.get('grounded', False),
        'sources': response.get('sources', [])
    })


# =============================================================================
# API ROUTES - DEBATES
# =============================================================================

@app.route('/api/debates', methods=['GET'])
def api_get_debates():
    """Get all debates"""
    debates = Debate.query.order_by(Debate.created_at.desc()).all()
    return jsonify([d.to_dict() for d in debates])


@app.route('/api/debates', methods=['POST'])
def api_create_debate():
    """Create and optionally run a debate"""
    data = request.get_json()

    if not data or not data.get('topic'):
        return jsonify({'error': 'Topic is required'}), 400

    if not data.get('persona_ids') or len(data['persona_ids']) < 2:
        return jsonify({'error': 'At least 2 personas are required'}), 400

    _, _, debate_service = get_services()

    try:
        debate = debate_service.create_debate(
            topic=data['topic'],
            persona_ids=data['persona_ids'],
            context=data.get('context')
        )

        # Run debate if requested
        if data.get('run_immediately', False):
            num_rounds = data.get('num_rounds', 2)
            debate = debate_service.run_full_debate(debate.id, num_rounds)

        return jsonify(debate.to_dict()), 201

    except ValueError as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/debates/<int:debate_id>', methods=['GET'])
def api_get_debate(debate_id):
    """Get a specific debate"""
    debate = Debate.query.get_or_404(debate_id)
    return jsonify(debate.to_dict())


@app.route('/api/debates/<int:debate_id>/run', methods=['POST'])
def api_run_debate(debate_id):
    """Run a pending debate"""
    debate = Debate.query.get_or_404(debate_id)

    if debate.status == 'completed':
        return jsonify({'error': 'Debate already completed'}), 400

    data = request.get_json() or {}
    num_rounds = data.get('num_rounds', 2)

    _, _, debate_service = get_services()

    debate = debate_service.run_full_debate(debate_id, num_rounds)
    return jsonify(debate.to_dict())


@app.route('/api/debates/<int:debate_id>/round', methods=['POST'])
def api_run_debate_round(debate_id):
    """Run a single round of debate"""
    debate = Debate.query.get_or_404(debate_id)

    if debate.status == 'completed':
        return jsonify({'error': 'Debate already completed'}), 400

    # Calculate next round number
    current_rounds = DebateMessage.query.filter_by(debate_id=debate_id).all()
    if current_rounds:
        max_round = max(m.round_number for m in current_rounds)
        next_round = max_round + 1
    else:
        next_round = 1

    _, _, debate_service = get_services()

    messages = debate_service.run_debate_round(debate_id, next_round)

    return jsonify({
        'round': next_round,
        'messages': [m.to_dict() for m in messages]
    })


@app.route('/api/debates/<int:debate_id>/summary', methods=['GET'])
def api_get_debate_summary(debate_id):
    """Get AI-generated summary of a debate"""
    Debate.query.get_or_404(debate_id)

    _, _, debate_service = get_services()

    summary = debate_service.get_debate_summary(debate_id)
    return jsonify(summary)


@app.route('/api/debates/<int:debate_id>', methods=['DELETE'])
def api_delete_debate(debate_id):
    """Delete a debate"""
    debate = Debate.query.get_or_404(debate_id)
    db.session.delete(debate)
    db.session.commit()
    return jsonify({'message': 'Debate deleted successfully'})


# =============================================================================
# API ROUTES - CROSS-CHECK
# =============================================================================

@app.route('/api/cross-check', methods=['POST'])
def api_cross_check():
    """Quick cross-check of multiple personas' views on a topic"""
    data = request.get_json()

    if not data or not data.get('topic'):
        return jsonify({'error': 'Topic is required'}), 400

    if not data.get('persona_ids') or len(data['persona_ids']) < 2:
        return jsonify({'error': 'At least 2 personas are required'}), 400

    _, _, debate_service = get_services()

    try:
        result = debate_service.cross_check_views(
            persona_ids=data['persona_ids'],
            topic=data['topic']
        )
        return jsonify(result)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# =============================================================================
# ERROR HANDLERS
# =============================================================================

@app.errorhandler(404)
def not_found(error):
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Resource not found'}), 404
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Internal server error'}), 500
    return render_template('500.html'), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
