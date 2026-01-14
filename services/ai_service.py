"""
Unified AI Service
Manages both Gemini (primary) and Claude (secondary) models
"""
import os
from typing import Optional, Literal

from services.gemini_service import GeminiService
from services.claude_service import ClaudeService


class AIService:
    """
    Unified service for AI operations.
    Uses Gemini as primary (with Google Search grounding) and Claude as secondary.
    """

    def __init__(self):
        """Initialize AI services based on available API keys."""
        self.gemini = None
        self.claude = None
        self.primary = None
        self.secondary = None

        # Initialize Gemini (primary)
        if os.getenv('GOOGLE_API_KEY'):
            try:
                self.gemini = GeminiService()
                self.primary = 'gemini'
                print("✓ Gemini initialized (primary)")
            except Exception as e:
                print(f"✗ Gemini initialization failed: {e}")

        # Initialize Claude (secondary)
        if os.getenv('ANTHROPIC_API_KEY'):
            try:
                self.claude = ClaudeService()
                if not self.primary:
                    self.primary = 'claude'
                    print("✓ Claude initialized (primary - Gemini unavailable)")
                else:
                    self.secondary = 'claude'
                    print("✓ Claude initialized (secondary)")
            except Exception as e:
                print(f"✗ Claude initialization failed: {e}")

        if not self.primary:
            raise ValueError(
                "No AI service available. Set GOOGLE_API_KEY (recommended) or ANTHROPIC_API_KEY."
            )

    def get_service(self, provider: str = None):
        """
        Get a specific AI service.

        Args:
            provider: 'gemini', 'claude', or None (uses primary)

        Returns:
            The requested service
        """
        if provider == 'gemini':
            if not self.gemini:
                raise ValueError("Gemini not configured. Set GOOGLE_API_KEY.")
            return self.gemini
        elif provider == 'claude':
            if not self.claude:
                raise ValueError("Claude not configured. Set ANTHROPIC_API_KEY.")
            return self.claude
        else:
            # Return primary
            return self.gemini if self.primary == 'gemini' else self.claude

    def generate(
        self,
        prompt: str,
        system_instruction: str = None,
        provider: str = None,
        use_search: bool = False
    ) -> dict:
        """
        Generate a response using the specified or primary provider.

        Args:
            prompt: The user prompt
            system_instruction: Optional system instruction
            provider: 'gemini', 'claude', or None (primary)
            use_search: Whether to use Google Search grounding (Gemini only)

        Returns:
            Dictionary with response and metadata
        """
        # If search is requested, must use Gemini
        if use_search:
            if not self.gemini:
                raise ValueError("Google Search requires Gemini. Set GOOGLE_API_KEY.")
            return self.gemini.generate_with_search(prompt, system_instruction)

        service = self.get_service(provider)

        if isinstance(service, GeminiService):
            return service.generate(prompt, system_instruction)
        else:
            return service.generate(prompt, system_instruction)

    def generate_persona_response(
        self,
        persona_name: str,
        persona_description: str,
        persona_specialty: str,
        knowledge_context: str,
        prompt: str,
        provider: str = None,
        use_search: bool = True
    ) -> dict:
        """
        Generate a response as a persona.

        Args:
            persona_name: Name of persona
            persona_description: Background
            persona_specialty: Expertise
            knowledge_context: Knowledge base content
            prompt: Question to answer
            provider: Which AI to use
            use_search: Use Google Search grounding

        Returns:
            Response dictionary
        """
        # Default: Use Gemini with search for real-time data
        if use_search and self.gemini:
            return self.gemini.generate_persona_response(
                persona_name=persona_name,
                persona_description=persona_description,
                persona_specialty=persona_specialty,
                knowledge_context=knowledge_context,
                prompt=prompt,
                use_search=True
            )

        # Fallback to specified provider or primary
        service = self.get_service(provider)

        if isinstance(service, GeminiService):
            return service.generate_persona_response(
                persona_name=persona_name,
                persona_description=persona_description,
                persona_specialty=persona_specialty,
                knowledge_context=knowledge_context,
                prompt=prompt,
                use_search=False
            )
        else:
            return service.generate_persona_response(
                persona_name=persona_name,
                persona_description=persona_description,
                persona_specialty=persona_specialty,
                knowledge_context=knowledge_context,
                prompt=prompt
            )

    def analyze_document(self, text: str, provider: str = None) -> dict:
        """
        Analyze a document and extract insights.

        Args:
            text: Document text
            provider: Which AI to use (default: primary)

        Returns:
            Analysis dictionary
        """
        service = self.get_service(provider)

        if isinstance(service, GeminiService):
            return service.extract_key_insights(text)
        else:
            return service.analyze_document(text)

    def generate_debate_response(
        self,
        persona_name: str,
        persona_description: str,
        persona_specialty: str,
        knowledge_context: str,
        debate_topic: str,
        previous_arguments: list,
        round_number: int,
        provider: str = None
    ) -> dict:
        """
        Generate a debate response.
        Uses Gemini with search by default for real-time data.
        """
        # Default: Gemini with search for current market data
        if self.gemini and provider != 'claude':
            return self.gemini.generate_debate_response(
                persona_name=persona_name,
                persona_description=persona_description,
                persona_specialty=persona_specialty,
                knowledge_context=knowledge_context,
                debate_topic=debate_topic,
                previous_arguments=previous_arguments,
                round_number=round_number
            )

        # Claude fallback
        if self.claude:
            return self.claude.generate_debate_response(
                persona_name=persona_name,
                persona_description=persona_description,
                persona_specialty=persona_specialty,
                knowledge_context=knowledge_context,
                debate_topic=debate_topic,
                previous_arguments=previous_arguments,
                round_number=round_number
            )

        raise ValueError("No AI service available for debate")

    def summarize_debate(self, topic: str, all_arguments: list, provider: str = None) -> dict:
        """
        Summarize a debate. Uses Gemini with search by default.
        """
        if self.gemini and provider != 'claude':
            return self.gemini.summarize_debate(topic, all_arguments)

        # Claude fallback
        if self.claude:
            args_text = "\n\n".join([
                f"**{arg['persona_name']}**: {arg['content']}"
                for arg in all_arguments
            ])

            prompt = f"""Summarize this economic debate:

Topic: {topic}

Arguments:
{args_text}

Provide:
1. Overview of each participant's position
2. Key points of agreement
3. Key points of disagreement
4. A balanced conclusion"""

            return self.claude.generate(prompt)

        raise ValueError("No AI service available for summary")

    @property
    def available_providers(self) -> list:
        """List available AI providers."""
        providers = []
        if self.gemini:
            providers.append({
                'id': 'gemini',
                'name': 'Google Gemini',
                'model': self.gemini.model,
                'features': ['search_grounding', 'real_time_data'],
                'primary': self.primary == 'gemini'
            })
        if self.claude:
            providers.append({
                'id': 'claude',
                'name': 'Anthropic Claude',
                'model': self.claude.model,
                'features': ['long_context', 'detailed_analysis'],
                'primary': self.primary == 'claude'
            })
        return providers
