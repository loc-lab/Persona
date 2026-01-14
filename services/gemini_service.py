"""
Gemini API Service with Google Search Grounding
Provides AI capabilities with real-time data from web search
"""
import json
import os
from typing import Optional

from google import genai
from google.genai import types


class GeminiService:
    """
    Service for interacting with Google's Gemini API.
    Supports regular generation and Google Search grounded responses.
    """

    def __init__(self, api_key: str = None, model: str = None):
        """
        Initialize the Gemini service.

        Args:
            api_key: Google API key. If not provided, uses GOOGLE_API_KEY env var.
            model: Model to use. Defaults to gemini-2.0-flash.
        """
        self.api_key = api_key or os.getenv('GOOGLE_API_KEY')
        if not self.api_key:
            raise ValueError("Google API key is required. Set GOOGLE_API_KEY environment variable.")

        self.model = model or os.getenv('GEMINI_MODEL', 'gemini-2.0-flash')
        self.client = genai.Client(api_key=self.api_key)

    def generate(self, prompt: str, system_instruction: str = None) -> dict:
        """
        Generate a response without search grounding.

        Args:
            prompt: The user prompt
            system_instruction: Optional system instruction

        Returns:
            Dictionary with response text and metadata
        """
        config = types.GenerateContentConfig()

        if system_instruction:
            config = types.GenerateContentConfig(
                system_instruction=system_instruction
            )

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config
        )

        return {
            'text': response.text,
            'model': self.model,
            'grounded': False,
            'sources': []
        }

    def generate_with_search(self, prompt: str, system_instruction: str = None) -> dict:
        """
        Generate a response with Google Search grounding for real-time data.

        Args:
            prompt: The user prompt
            system_instruction: Optional system instruction

        Returns:
            Dictionary with response text, sources, and metadata
        """
        # Create Google Search tool for grounding
        google_search_tool = types.Tool(
            google_search=types.GoogleSearch()
        )

        config = types.GenerateContentConfig(
            tools=[google_search_tool]
        )

        if system_instruction:
            config = types.GenerateContentConfig(
                tools=[google_search_tool],
                system_instruction=system_instruction
            )

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config
        )

        # Extract grounding metadata if available
        sources = []
        search_queries = []

        if hasattr(response, 'candidates') and response.candidates:
            candidate = response.candidates[0]
            if hasattr(candidate, 'grounding_metadata') and candidate.grounding_metadata:
                metadata = candidate.grounding_metadata

                # Extract search queries used
                if hasattr(metadata, 'web_search_queries'):
                    search_queries = list(metadata.web_search_queries or [])

                # Extract source chunks
                if hasattr(metadata, 'grounding_chunks'):
                    for chunk in (metadata.grounding_chunks or []):
                        if hasattr(chunk, 'web'):
                            sources.append({
                                'type': 'web',
                                'uri': chunk.web.uri if hasattr(chunk.web, 'uri') else '',
                                'title': chunk.web.title if hasattr(chunk.web, 'title') else ''
                            })

        return {
            'text': response.text,
            'model': self.model,
            'grounded': True,
            'sources': sources,
            'search_queries': search_queries
        }

    def generate_persona_response(
        self,
        persona_name: str,
        persona_description: str,
        persona_specialty: str,
        knowledge_context: str,
        prompt: str,
        use_search: bool = True
    ) -> dict:
        """
        Generate a response as a specific persona with their knowledge base.

        Args:
            persona_name: Name of the persona
            persona_description: Description of the persona's background
            persona_specialty: Area of expertise
            knowledge_context: Relevant knowledge chunks from their knowledge base
            prompt: The question or topic to respond to
            use_search: Whether to use Google Search for current data

        Returns:
            Dictionary with response and sources
        """
        system_instruction = f"""You are {persona_name}, a macro economic researcher and analyst.

Background: {persona_description}

Specialty: {persona_specialty}

You have the following knowledge and opinions from your research and writings:

{knowledge_context}

Instructions:
- Respond as {persona_name} would, based on their documented views and analysis style
- Reference your past research and opinions when relevant
- Be specific about your economic views and predictions
- If asked about current events, incorporate the latest data while maintaining consistency with your established views
- Be direct and opinionated - you are known for having strong, well-reasoned positions
- Cite specific data points and sources when making claims
"""

        if use_search:
            return self.generate_with_search(prompt, system_instruction)
        else:
            return self.generate(prompt, system_instruction)

    def generate_debate_response(
        self,
        persona_name: str,
        persona_description: str,
        persona_specialty: str,
        knowledge_context: str,
        debate_topic: str,
        previous_arguments: list,
        round_number: int
    ) -> dict:
        """
        Generate a debate response for a persona, considering previous arguments.

        Args:
            persona_name: Name of the persona
            persona_description: Description of the persona
            persona_specialty: Area of expertise
            knowledge_context: Relevant knowledge from their knowledge base
            debate_topic: The topic being debated
            previous_arguments: List of previous arguments in the debate
            round_number: Current round number

        Returns:
            Dictionary with debate response and sources
        """
        # Format previous arguments
        prev_args_text = ""
        if previous_arguments:
            prev_args_text = "\n\nPrevious arguments in this debate:\n"
            for arg in previous_arguments:
                prev_args_text += f"\n{arg['persona_name']}: {arg['content']}\n"

        system_instruction = f"""You are {persona_name}, participating in a debate on macroeconomic topics.

Background: {persona_description}
Specialty: {persona_specialty}

Your documented views and research:
{knowledge_context}

Instructions for this debate:
- This is round {round_number} of the debate
- Respond directly to the topic and any previous arguments
- Challenge other participants' views when you disagree
- Support your position with data and your documented research
- Be concise but substantive (aim for 2-3 paragraphs)
- Acknowledge valid points from others while defending your core positions
- Use current market data to support your arguments when relevant
"""

        prompt = f"""Debate Topic: {debate_topic}
{prev_args_text}

Now provide your argument for round {round_number}. Address the topic and respond to any previous arguments."""

        return self.generate_with_search(prompt, system_instruction)

    def summarize_debate(self, topic: str, all_arguments: list) -> dict:
        """
        Generate a summary of a completed debate.

        Args:
            topic: The debate topic
            all_arguments: All arguments made during the debate

        Returns:
            Dictionary with summary text
        """
        args_text = "\n\n".join([
            f"**{arg['persona_name']}**: {arg['content']}"
            for arg in all_arguments
        ])

        prompt = f"""Summarize this economic debate:

Topic: {topic}

Arguments:
{args_text}

Provide:
1. A brief overview of each participant's main position
2. Key points of agreement
3. Key points of disagreement
4. Current market data that supports or contradicts each position
5. A balanced conclusion
"""

        return self.generate_with_search(prompt)

    def extract_key_insights(self, text: str) -> dict:
        """
        Extract key economic insights from text (useful for PDF processing).

        Args:
            text: Text to analyze

        Returns:
            Dictionary with extracted insights
        """
        prompt = f"""Analyze this economic text and extract:
1. Main economic thesis or argument
2. Key predictions or forecasts
3. Supporting data points mentioned
4. Risk factors identified
5. Recommended actions or positions

Text:
{text[:4000]}  # Limit to avoid token limits

Provide a structured summary."""

        return self.generate(prompt)
