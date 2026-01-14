"""
Claude API Service
Provides Anthropic Claude integration as secondary/fallback model
"""
import os
from typing import Optional

import anthropic


class ClaudeService:
    """
    Service for interacting with Anthropic's Claude API.
    Used as secondary model alongside Gemini.
    """

    def __init__(self, api_key: str = None, model: str = None):
        """
        Initialize the Claude service.

        Args:
            api_key: Anthropic API key. If not provided, uses ANTHROPIC_API_KEY env var.
            model: Model to use. Defaults to claude-sonnet-4-20250514.
        """
        self.api_key = api_key or os.getenv('ANTHROPIC_API_KEY')
        if not self.api_key:
            raise ValueError("Anthropic API key is required. Set ANTHROPIC_API_KEY environment variable.")

        self.model = model or os.getenv('CLAUDE_MODEL', 'claude-sonnet-4-20250514')
        self.client = anthropic.Anthropic(api_key=self.api_key)

    def generate(self, prompt: str, system_instruction: str = None, max_tokens: int = 4096) -> dict:
        """
        Generate a response from Claude.

        Args:
            prompt: The user prompt
            system_instruction: Optional system instruction
            max_tokens: Maximum tokens in response

        Returns:
            Dictionary with response text and metadata
        """
        messages = [{"role": "user", "content": prompt}]

        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": messages
        }

        if system_instruction:
            kwargs["system"] = system_instruction

        response = self.client.messages.create(**kwargs)

        return {
            'text': response.content[0].text,
            'model': self.model,
            'provider': 'anthropic',
            'usage': {
                'input_tokens': response.usage.input_tokens,
                'output_tokens': response.usage.output_tokens
            }
        }

    def generate_persona_response(
        self,
        persona_name: str,
        persona_description: str,
        persona_specialty: str,
        knowledge_context: str,
        prompt: str
    ) -> dict:
        """
        Generate a response as a specific persona.

        Args:
            persona_name: Name of the persona
            persona_description: Description of the persona's background
            persona_specialty: Area of expertise
            knowledge_context: Relevant knowledge chunks
            prompt: The question or topic

        Returns:
            Dictionary with response and metadata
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
- Be direct and opinionated - you are known for having strong, well-reasoned positions
- Cite specific data points when making claims
"""

        return self.generate(prompt, system_instruction)

    def analyze_document(self, text: str) -> dict:
        """
        Analyze a document and extract key insights.

        Args:
            text: Document text to analyze

        Returns:
            Dictionary with extracted insights
        """
        prompt = f"""Analyze this economic/financial document and extract:

1. **Main Thesis**: The core argument or position
2. **Key Predictions**: Any forecasts or expectations mentioned
3. **Supporting Evidence**: Data points, charts, or research cited
4. **Risk Factors**: Potential risks or counter-arguments acknowledged
5. **Actionable Insights**: Recommended positions or strategies
6. **Key Topics**: List of main topics covered (comma-separated)

Document:
{text[:6000]}

Provide a structured analysis in markdown format."""

        return self.generate(prompt)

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
        Generate a debate response for a persona.

        Args:
            persona_name: Name of the persona
            persona_description: Description
            persona_specialty: Expertise area
            knowledge_context: Relevant knowledge
            debate_topic: Topic being debated
            previous_arguments: Previous arguments in debate
            round_number: Current round

        Returns:
            Dictionary with debate response
        """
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

Instructions:
- This is round {round_number} of the debate
- Respond directly to the topic and any previous arguments
- Challenge other participants' views when you disagree
- Support your position with data and your documented research
- Be concise but substantive (2-3 paragraphs)
- Acknowledge valid points while defending your core positions
"""

        prompt = f"""Debate Topic: {debate_topic}
{prev_args_text}

Provide your argument for round {round_number}."""

        return self.generate(prompt, system_instruction)
