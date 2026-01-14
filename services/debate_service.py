"""
Debate Service
Orchestrates debates between multiple personas with their knowledge bases
"""
import json
from datetime import datetime
from typing import List, Optional

from models import db, Persona, KnowledgeChunk, Debate, DebateParticipant, DebateMessage
from services.gemini_service import GeminiService


class DebateService:
    """
    Service for managing and running debates between personas.
    Coordinates knowledge retrieval, response generation, and debate flow.
    """

    def __init__(self, gemini_service: GeminiService = None):
        """
        Initialize the debate service.

        Args:
            gemini_service: Optional GeminiService instance. Creates one if not provided.
        """
        self.gemini = gemini_service or GeminiService()

    def create_debate(self, topic: str, persona_ids: List[int], context: str = None) -> Debate:
        """
        Create a new debate session.

        Args:
            topic: The debate topic
            persona_ids: List of persona IDs to participate (2-3 recommended)
            context: Additional context or specific question

        Returns:
            Created Debate object
        """
        if len(persona_ids) < 2:
            raise ValueError("At least 2 personas are required for a debate")

        if len(persona_ids) > 4:
            raise ValueError("Maximum 4 personas allowed per debate")

        # Verify all personas exist
        personas = Persona.query.filter(Persona.id.in_(persona_ids)).all()
        if len(personas) != len(persona_ids):
            raise ValueError("One or more persona IDs are invalid")

        # Create debate
        debate = Debate(
            topic=topic,
            context=context,
            status='pending'
        )
        db.session.add(debate)
        db.session.flush()  # Get the debate ID

        # Add participants
        for order, persona_id in enumerate(persona_ids):
            participant = DebateParticipant(
                debate_id=debate.id,
                persona_id=persona_id,
                order=order
            )
            db.session.add(participant)

        db.session.commit()
        return debate

    def get_persona_knowledge(self, persona_id: int, topic: str, limit: int = 5) -> str:
        """
        Retrieve relevant knowledge chunks for a persona based on the topic.

        Args:
            persona_id: ID of the persona
            topic: Topic to find relevant knowledge for
            limit: Maximum number of chunks to retrieve

        Returns:
            Concatenated relevant knowledge text
        """
        # Simple keyword-based retrieval
        # In production, you'd use embeddings/vector search
        topic_words = topic.lower().split()

        chunks = KnowledgeChunk.query.filter(
            KnowledgeChunk.persona_id == persona_id
        ).all()

        # Score chunks by keyword overlap
        scored_chunks = []
        for chunk in chunks:
            content_lower = chunk.content.lower()
            keywords = (chunk.keywords or '').lower()

            score = 0
            for word in topic_words:
                if word in content_lower:
                    score += content_lower.count(word)
                if word in keywords:
                    score += 5  # Boost for keyword match

            if score > 0:
                scored_chunks.append((score, chunk))

        # Sort by score and get top chunks
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        top_chunks = [chunk for _, chunk in scored_chunks[:limit]]

        if not top_chunks:
            # If no relevant chunks found, get most recent
            top_chunks = KnowledgeChunk.query.filter(
                KnowledgeChunk.persona_id == persona_id
            ).order_by(KnowledgeChunk.created_at.desc()).limit(limit).all()

        # Concatenate knowledge
        knowledge_text = "\n\n---\n\n".join([
            f"[From document, page {chunk.page_number or 'N/A'}]\n{chunk.content}"
            for chunk in top_chunks
        ])

        return knowledge_text or "No specific knowledge base entries found for this persona yet."

    def run_debate_round(self, debate_id: int, round_number: int) -> List[DebateMessage]:
        """
        Run a single round of debate where each participant responds.

        Args:
            debate_id: ID of the debate
            round_number: Current round number

        Returns:
            List of DebateMessage objects created in this round
        """
        debate = Debate.query.get(debate_id)
        if not debate:
            raise ValueError(f"Debate {debate_id} not found")

        debate.status = 'in_progress'
        db.session.commit()

        # Get participants in order
        participants = DebateParticipant.query.filter_by(
            debate_id=debate_id
        ).order_by(DebateParticipant.order).all()

        # Get previous arguments
        previous_messages = DebateMessage.query.filter_by(
            debate_id=debate_id
        ).order_by(DebateMessage.created_at).all()

        previous_arguments = [
            {
                'persona_name': msg.persona.name,
                'content': msg.content
            }
            for msg in previous_messages
        ]

        round_messages = []

        for participant in participants:
            persona = participant.persona

            # Get relevant knowledge for this persona
            knowledge = self.get_persona_knowledge(persona.id, debate.topic)

            # Generate response
            response = self.gemini.generate_debate_response(
                persona_name=persona.name,
                persona_description=persona.description or '',
                persona_specialty=persona.specialty or '',
                knowledge_context=knowledge,
                debate_topic=debate.topic,
                previous_arguments=previous_arguments,
                round_number=round_number
            )

            # Create message
            message = DebateMessage(
                debate_id=debate_id,
                persona_id=persona.id,
                content=response['text'],
                sources=json.dumps(response.get('sources', [])),
                round_number=round_number
            )
            db.session.add(message)
            db.session.flush()

            round_messages.append(message)

            # Add to previous arguments for next participant
            previous_arguments.append({
                'persona_name': persona.name,
                'content': response['text']
            })

        db.session.commit()
        return round_messages

    def run_full_debate(self, debate_id: int, num_rounds: int = 2) -> Debate:
        """
        Run a complete debate with multiple rounds.

        Args:
            debate_id: ID of the debate
            num_rounds: Number of rounds to run

        Returns:
            Completed Debate object
        """
        for round_num in range(1, num_rounds + 1):
            self.run_debate_round(debate_id, round_num)

        debate = Debate.query.get(debate_id)
        debate.status = 'completed'
        debate.completed_at = datetime.utcnow()
        db.session.commit()

        return debate

    def get_debate_summary(self, debate_id: int) -> dict:
        """
        Get a summary of a completed debate.

        Args:
            debate_id: ID of the debate

        Returns:
            Dictionary with debate summary
        """
        debate = Debate.query.get(debate_id)
        if not debate:
            raise ValueError(f"Debate {debate_id} not found")

        messages = DebateMessage.query.filter_by(
            debate_id=debate_id
        ).order_by(DebateMessage.created_at).all()

        all_arguments = [
            {
                'persona_name': msg.persona.name,
                'content': msg.content
            }
            for msg in messages
        ]

        summary = self.gemini.summarize_debate(debate.topic, all_arguments)

        return {
            'debate': debate.to_dict(),
            'summary': summary['text'],
            'sources': summary.get('sources', [])
        }

    def cross_check_views(self, persona_ids: List[int], topic: str) -> dict:
        """
        Quick cross-check of multiple personas' views on a topic without full debate.

        Args:
            persona_ids: List of persona IDs to compare
            topic: Topic to compare views on

        Returns:
            Dictionary with each persona's view and a comparison
        """
        personas = Persona.query.filter(Persona.id.in_(persona_ids)).all()

        views = []
        for persona in personas:
            knowledge = self.get_persona_knowledge(persona.id, topic)

            response = self.gemini.generate_persona_response(
                persona_name=persona.name,
                persona_description=persona.description or '',
                persona_specialty=persona.specialty or '',
                knowledge_context=knowledge,
                prompt=f"What is your view on: {topic}? Be concise but specific about your position.",
                use_search=True
            )

            views.append({
                'persona_id': persona.id,
                'persona_name': persona.name,
                'specialty': persona.specialty,
                'view': response['text'],
                'sources': response.get('sources', [])
            })

        # Generate comparison
        comparison_prompt = f"""Compare these economic views on "{topic}":

{chr(10).join([f"**{v['persona_name']}** ({v['specialty']}): {v['view']}" for v in views])}

Identify:
1. Points of agreement
2. Points of disagreement
3. Which view is better supported by current data
4. Key risks each analyst might be missing
"""

        comparison = self.gemini.generate_with_search(comparison_prompt)

        return {
            'topic': topic,
            'views': views,
            'comparison': comparison['text'],
            'comparison_sources': comparison.get('sources', [])
        }
