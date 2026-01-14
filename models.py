"""
Database models for Persona Knowledge Base
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Persona(db.Model):
    """
    Represents a macro economic researcher or analyst persona.
    Each persona has their own knowledge base built from imported documents.
    """
    __tablename__ = 'personas'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    specialty = db.Column(db.String(200))  # e.g., "Macro Economics", "Commodities", "Fixed Income"
    source_url = db.Column(db.String(500))  # e.g., Substack URL
    avatar_color = db.Column(db.String(7), default='#3B82F6')  # Hex color for UI
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    documents = db.relationship('Document', backref='persona', lazy='dynamic', cascade='all, delete-orphan')
    knowledge_chunks = db.relationship('KnowledgeChunk', backref='persona', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Persona {self.name}>'

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'specialty': self.specialty,
            'source_url': self.source_url,
            'avatar_color': self.avatar_color,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'document_count': self.documents.count(),
            'knowledge_count': self.knowledge_chunks.count()
        }


class Document(db.Model):
    """
    Represents an imported PDF document for a persona.
    Tracks import history and document metadata.
    """
    __tablename__ = 'documents'

    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('personas.id'), nullable=False)
    filename = db.Column(db.String(500), nullable=False)
    original_filename = db.Column(db.String(500))
    file_path = db.Column(db.String(1000))
    file_size = db.Column(db.Integer)  # bytes
    page_count = db.Column(db.Integer)
    title = db.Column(db.String(500))
    author = db.Column(db.String(200))
    publish_date = db.Column(db.Date)
    import_date = db.Column(db.DateTime, default=datetime.utcnow)
    processed = db.Column(db.Boolean, default=False)
    processing_error = db.Column(db.Text)

    # Relationships
    chunks = db.relationship('KnowledgeChunk', backref='document', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Document {self.filename}>'

    def to_dict(self):
        return {
            'id': self.id,
            'persona_id': self.persona_id,
            'filename': self.filename,
            'original_filename': self.original_filename,
            'file_size': self.file_size,
            'page_count': self.page_count,
            'title': self.title,
            'author': self.author,
            'publish_date': self.publish_date.isoformat() if self.publish_date else None,
            'import_date': self.import_date.isoformat() if self.import_date else None,
            'processed': self.processed,
            'chunk_count': self.chunks.count()
        }


class KnowledgeChunk(db.Model):
    """
    Represents a chunk of knowledge extracted from documents.
    Each chunk is a digestible piece of information that can be used for context.
    """
    __tablename__ = 'knowledge_chunks'

    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('personas.id'), nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=True)
    content = db.Column(db.Text, nullable=False)
    chunk_index = db.Column(db.Integer)  # Order within document
    page_number = db.Column(db.Integer)
    topic = db.Column(db.String(200))  # Auto-extracted or manual topic tag
    keywords = db.Column(db.Text)  # Comma-separated keywords
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<KnowledgeChunk {self.id} - {self.topic}>'

    def to_dict(self):
        return {
            'id': self.id,
            'persona_id': self.persona_id,
            'document_id': self.document_id,
            'content': self.content,
            'chunk_index': self.chunk_index,
            'page_number': self.page_number,
            'topic': self.topic,
            'keywords': self.keywords.split(',') if self.keywords else [],
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Debate(db.Model):
    """
    Represents a debate session between multiple personas.
    Stores the topic, participants, and the debate history.
    """
    __tablename__ = 'debates'

    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.Text, nullable=False)
    context = db.Column(db.Text)  # Additional context or question
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    status = db.Column(db.String(50), default='pending')  # pending, in_progress, completed

    # Relationships
    participants = db.relationship('DebateParticipant', backref='debate', lazy='dynamic', cascade='all, delete-orphan')
    messages = db.relationship('DebateMessage', backref='debate', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Debate {self.id} - {self.topic[:50]}>'

    def to_dict(self):
        return {
            'id': self.id,
            'topic': self.topic,
            'context': self.context,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'status': self.status,
            'participants': [p.to_dict() for p in self.participants],
            'messages': [m.to_dict() for m in self.messages.order_by(DebateMessage.created_at)]
        }


class DebateParticipant(db.Model):
    """Links personas to debates they participate in"""
    __tablename__ = 'debate_participants'

    id = db.Column(db.Integer, primary_key=True)
    debate_id = db.Column(db.Integer, db.ForeignKey('debates.id'), nullable=False)
    persona_id = db.Column(db.Integer, db.ForeignKey('personas.id'), nullable=False)
    order = db.Column(db.Integer)  # Speaking order

    persona = db.relationship('Persona')

    def to_dict(self):
        return {
            'id': self.id,
            'persona_id': self.persona_id,
            'persona_name': self.persona.name if self.persona else None,
            'order': self.order
        }


class DebateMessage(db.Model):
    """Individual messages/arguments in a debate"""
    __tablename__ = 'debate_messages'

    id = db.Column(db.Integer, primary_key=True)
    debate_id = db.Column(db.Integer, db.ForeignKey('debates.id'), nullable=False)
    persona_id = db.Column(db.Integer, db.ForeignKey('personas.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sources = db.Column(db.Text)  # JSON string of sources used (knowledge chunks + web sources)
    round_number = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    persona = db.relationship('Persona')

    def to_dict(self):
        import json
        return {
            'id': self.id,
            'persona_id': self.persona_id,
            'persona_name': self.persona.name if self.persona else None,
            'persona_color': self.persona.avatar_color if self.persona else '#666',
            'content': self.content,
            'sources': json.loads(self.sources) if self.sources else [],
            'round_number': self.round_number,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
