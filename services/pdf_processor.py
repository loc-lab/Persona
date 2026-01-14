"""
PDF Processing Service
Handles extraction and chunking of PDF documents for knowledge base
Supports optional AI-powered analysis using Gemini or Claude
"""
import os
import re
from datetime import datetime
from typing import Optional

import fitz  # PyMuPDF


class PDFProcessor:
    """
    Processes PDF files and extracts text content into chunks
    suitable for knowledge base storage and retrieval.
    Optionally uses AI for enhanced analysis.
    """

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200, ai_service=None):
        """
        Initialize the PDF processor.

        Args:
            chunk_size: Target size for each text chunk in characters
            chunk_overlap: Number of overlapping characters between chunks
            ai_service: Optional AIService for enhanced analysis
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.ai_service = ai_service

    def extract_text(self, file_path: str) -> dict:
        """
        Extract text and metadata from a PDF file.

        Args:
            file_path: Path to the PDF file

        Returns:
            Dictionary containing:
                - text: Full extracted text
                - pages: List of page texts
                - metadata: Document metadata
                - page_count: Number of pages
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF file not found: {file_path}")

        doc = fitz.open(file_path)

        pages = []
        full_text = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")
            pages.append({
                'page_number': page_num + 1,
                'text': text
            })
            full_text.append(text)

        metadata = doc.metadata or {}

        result = {
            'text': '\n\n'.join(full_text),
            'pages': pages,
            'metadata': {
                'title': metadata.get('title', ''),
                'author': metadata.get('author', ''),
                'subject': metadata.get('subject', ''),
                'creator': metadata.get('creator', ''),
                'creation_date': self._parse_pdf_date(metadata.get('creationDate', '')),
            },
            'page_count': len(doc),
            'file_size': os.path.getsize(file_path)
        }

        doc.close()
        return result

    def _parse_pdf_date(self, date_str: str) -> Optional[datetime]:
        """Parse PDF date format (D:YYYYMMDDHHmmSS) to datetime"""
        if not date_str:
            return None

        # Remove 'D:' prefix if present
        date_str = date_str.replace('D:', '')

        try:
            # Basic PDF date format: YYYYMMDDHHmmSS
            if len(date_str) >= 8:
                return datetime.strptime(date_str[:8], '%Y%m%d')
        except ValueError:
            pass

        return None

    def chunk_text(self, text: str, page_mapping: list = None) -> list:
        """
        Split text into overlapping chunks suitable for knowledge base.

        Args:
            text: Full text to chunk
            page_mapping: Optional list of page texts for page number tracking

        Returns:
            List of chunk dictionaries with content and metadata
        """
        # Clean the text
        text = self._clean_text(text)

        if not text:
            return []

        chunks = []
        sentences = self._split_into_sentences(text)

        current_chunk = []
        current_length = 0
        chunk_index = 0

        for sentence in sentences:
            sentence_length = len(sentence)

            # If adding this sentence exceeds chunk size, save current chunk
            if current_length + sentence_length > self.chunk_size and current_chunk:
                chunk_text = ' '.join(current_chunk)
                chunks.append({
                    'content': chunk_text,
                    'chunk_index': chunk_index,
                    'page_number': self._find_page_number(chunk_text, page_mapping),
                    'char_count': len(chunk_text)
                })
                chunk_index += 1

                # Keep overlap from the end of current chunk
                overlap_text = chunk_text[-self.chunk_overlap:] if len(chunk_text) > self.chunk_overlap else chunk_text
                current_chunk = [overlap_text]
                current_length = len(overlap_text)

            current_chunk.append(sentence)
            current_length += sentence_length

        # Don't forget the last chunk
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            if len(chunk_text.strip()) > 50:  # Only add if meaningful content
                chunks.append({
                    'content': chunk_text,
                    'chunk_index': chunk_index,
                    'page_number': self._find_page_number(chunk_text, page_mapping),
                    'char_count': len(chunk_text)
                })

        return chunks

    def _clean_text(self, text: str) -> str:
        """Clean and normalize extracted text"""
        # Replace multiple whitespace with single space
        text = re.sub(r'\s+', ' ', text)

        # Remove excessive newlines but keep paragraph breaks
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Remove page numbers and headers/footers (common patterns)
        text = re.sub(r'\n\d+\n', '\n', text)

        # Strip leading/trailing whitespace
        text = text.strip()

        return text

    def _split_into_sentences(self, text: str) -> list:
        """Split text into sentences"""
        # Simple sentence splitting on common terminators
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]

    def _find_page_number(self, chunk_text: str, page_mapping: list) -> Optional[int]:
        """Find which page a chunk most likely belongs to"""
        if not page_mapping:
            return None

        # Find the page that contains the most of this chunk's content
        chunk_words = set(chunk_text.lower().split()[:20])  # Use first 20 words

        best_match = None
        best_score = 0

        for page in page_mapping:
            page_words = set(page['text'].lower().split())
            overlap = len(chunk_words & page_words)

            if overlap > best_score:
                best_score = overlap
                best_match = page['page_number']

        return best_match

    def extract_topics(self, text: str) -> list:
        """
        Extract potential topic keywords from text.
        Uses simple heuristics - can be enhanced with NLP.
        """
        # Common macro economics keywords
        macro_keywords = [
            'inflation', 'deflation', 'gdp', 'interest rate', 'monetary policy',
            'fiscal policy', 'federal reserve', 'fed', 'ecb', 'central bank',
            'bond', 'yield', 'treasury', 'equity', 'stock', 'market',
            'recession', 'growth', 'employment', 'unemployment', 'labor',
            'commodity', 'oil', 'gold', 'currency', 'dollar', 'euro',
            'trade', 'tariff', 'debt', 'deficit', 'surplus', 'liquidity',
            'quantitative easing', 'qe', 'tightening', 'stimulus',
            'cpi', 'pce', 'payroll', 'housing', 'consumer', 'retail',
            'bitcoin', 'crypto', 'energy', 'china', 'europe', 'japan',
            'sovereign', 'credit', 'spread', 'duration', 'real rate'
        ]

        text_lower = text.lower()
        found_topics = []

        for keyword in macro_keywords:
            if keyword in text_lower:
                found_topics.append(keyword)

        return found_topics[:10]  # Return top 10 found topics

    def analyze_with_ai(self, text: str, provider: str = None) -> dict:
        """
        Use AI to analyze document and extract insights.

        Args:
            text: Document text to analyze
            provider: 'gemini', 'claude', or None (primary)

        Returns:
            Dictionary with AI-extracted insights
        """
        if not self.ai_service:
            return None

        try:
            # Truncate if too long
            analysis_text = text[:8000] if len(text) > 8000 else text

            result = self.ai_service.analyze_document(analysis_text, provider)
            return {
                'analysis': result.get('text', ''),
                'provider': provider or 'primary',
                'success': True
            }
        except Exception as e:
            return {
                'analysis': None,
                'error': str(e),
                'success': False
            }

    def extract_topics_with_ai(self, text: str, provider: str = None) -> list:
        """
        Use AI to extract topics more intelligently.

        Args:
            text: Text to analyze
            provider: Which AI to use

        Returns:
            List of topics
        """
        if not self.ai_service:
            return self.extract_topics(text)

        try:
            prompt = f"""Extract the main topics from this economic/financial text.
Return ONLY a comma-separated list of topics (no explanations).
Focus on: economic concepts, market themes, asset classes, regions, policies.

Text:
{text[:4000]}

Topics:"""

            result = self.ai_service.generate(prompt, provider=provider)
            topics_str = result.get('text', '')

            # Parse comma-separated topics
            topics = [t.strip().lower() for t in topics_str.split(',')]
            topics = [t for t in topics if t and len(t) < 50]  # Filter invalid

            return topics[:15]

        except Exception:
            # Fallback to keyword matching
            return self.extract_topics(text)

    def process_pdf(self, file_path: str, use_ai: bool = False, ai_provider: str = None) -> dict:
        """
        Complete PDF processing pipeline.

        Args:
            file_path: Path to the PDF file
            use_ai: Whether to use AI for enhanced analysis
            ai_provider: 'gemini', 'claude', or None (primary)

        Returns:
            Dictionary with extracted data, chunks, and metadata
        """
        # Extract text and metadata
        extraction = self.extract_text(file_path)

        # Create chunks
        chunks = self.chunk_text(extraction['text'], extraction['pages'])

        # Extract topics (with or without AI)
        if use_ai and self.ai_service:
            topics = self.extract_topics_with_ai(extraction['text'], ai_provider)
        else:
            topics = self.extract_topics(extraction['text'])

        # Add topics to chunks
        for chunk in chunks:
            if use_ai and self.ai_service:
                chunk_topics = self.extract_topics_with_ai(chunk['content'], ai_provider)
            else:
                chunk_topics = self.extract_topics(chunk['content'])
            chunk['topics'] = chunk_topics
            chunk['keywords'] = ','.join(chunk_topics)

        result = {
            'metadata': extraction['metadata'],
            'page_count': extraction['page_count'],
            'file_size': extraction['file_size'],
            'chunks': chunks,
            'topics': topics,
            'total_characters': len(extraction['text']),
            'chunk_count': len(chunks),
            'ai_enhanced': use_ai and self.ai_service is not None
        }

        # Optional: Full document AI analysis
        if use_ai and self.ai_service:
            ai_analysis = self.analyze_with_ai(extraction['text'], ai_provider)
            if ai_analysis and ai_analysis.get('success'):
                result['ai_analysis'] = ai_analysis['analysis']

        return result
