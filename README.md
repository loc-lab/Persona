# Persona Knowledge Base

A platform for managing macro economic researcher personas, building their knowledge bases from PDFs (Substack exports, research papers), and facilitating cross-checking and debates between multiple analysts.

## Features

- **Persona Management**: Create and manage profiles for macro economic researchers
- **PDF Import**: Upload PDFs to build each persona's knowledge base (weekly updates supported)
- **AI-Powered Analysis**: Optional AI analysis of PDFs during import
- **Ask Persona**: Query individual personas and get responses based on their documented views
- **Cross-Check**: Compare views from 2-3 personas on any topic
- **Debates**: Run multi-round debates between personas with real-time market data
- **Dual AI Support**: Use both Gemini (with Google Search) and Claude

## AI Models

The app supports two AI providers:

| Provider | Role | Features | Best For |
|----------|------|----------|----------|
| **Gemini** | Primary | Google Search grounding, real-time data | Market data, current events |
| **Claude** | Secondary | Long context, detailed analysis | Deep document analysis |

**Recommended**: Use Gemini as primary for real-time market data via Google Search grounding.

## Tech Stack

- **Backend**: Flask (Python)
- **Database**: SQLite (default) / PostgreSQL
- **AI**: Google Gemini + Anthropic Claude
- **PDF Processing**: PyMuPDF
- **Frontend**: TailwindCSS + Alpine.js

## Setup

### 1. Clone and Install

```bash
git clone <repo-url>
cd Persona
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and add your API keys:

```env
# Required: At least one API key
GOOGLE_API_KEY=your-google-api-key-here    # Primary (recommended)
ANTHROPIC_API_KEY=your-anthropic-key-here  # Secondary (optional)
```

Get your API keys:
- **Gemini**: https://aistudio.google.com/app/apikey
- **Claude**: https://console.anthropic.com/

### 3. Run the Application

```bash
python app.py
```

Visit http://localhost:5000

## Usage

### Adding a Persona

1. Go to **Personas** → **Add Persona**
2. Enter the researcher's name, specialty, and background
3. Optionally add their Substack URL

### Building Knowledge Base

1. Go to a persona's detail page
2. Click **Upload PDF** in the Documents tab
3. Upload PDFs from their Substack or research papers
4. **Optional**: Enable "AI Analysis" for smarter topic extraction
5. The system extracts and chunks the content automatically

### Asking Questions

1. Go to a persona's detail page
2. Use the **Ask** tab to ask questions
3. Select AI provider (Gemini for real-time data, Claude for deep analysis)
4. Enable "Include current market data" for real-time information (Gemini only)
5. The persona responds based on their documented views + current data

### Running a Debate

1. Go to **Debates** → **New Debate**
2. Enter a topic (e.g., "Will the Fed cut rates in 2025?")
3. Select 2-4 personas to participate
4. Choose number of rounds and run the debate
5. View each persona's arguments and sources

### Quick Cross-Check

1. From the Dashboard, use the **Quick Cross-Check** section
2. Enter a topic and select personas
3. Get a side-by-side comparison of views

## API Endpoints

### AI Providers
- `GET /api/ai/providers` - List available AI providers

### Personas
- `GET /api/personas` - List all personas
- `POST /api/personas` - Create persona
- `GET /api/personas/:id` - Get persona details
- `PUT /api/personas/:id` - Update persona
- `DELETE /api/personas/:id` - Delete persona

### Documents & Knowledge
- `POST /api/personas/:id/upload` - Upload PDF (supports `use_ai=true`, `ai_provider=gemini|claude`)
- `GET /api/personas/:id/documents` - List documents
- `GET /api/personas/:id/knowledge` - Get knowledge chunks
- `DELETE /api/documents/:id` - Delete document

### Ask & Chat
- `POST /api/personas/:id/ask` - Ask a question (supports `provider=gemini|claude`, `use_search=true`)

### Debates
- `GET /api/debates` - List debates
- `POST /api/debates` - Create debate
- `GET /api/debates/:id` - Get debate details
- `POST /api/debates/:id/run` - Run full debate
- `POST /api/debates/:id/round` - Run single round
- `GET /api/debates/:id/summary` - Get AI summary

### Cross-Check
- `POST /api/cross-check` - Compare persona views on topic

## Project Structure

```
Persona/
├── app.py                  # Main Flask application
├── config.py               # Configuration
├── models.py               # Database models
├── services/
│   ├── ai_service.py       # Unified AI service (Gemini + Claude)
│   ├── gemini_service.py   # Gemini API with Google Search
│   ├── claude_service.py   # Claude API integration
│   ├── pdf_processor.py    # PDF extraction & AI analysis
│   └── debate_service.py   # Debate orchestration
├── templates/              # HTML templates
├── uploads/                # PDF storage (gitignored)
└── requirements.txt
```

## Example Personas

Here are some macro researchers you might add:

- **Luke Gromen** - FFTT, fiscal dominance, gold, energy
- **Lyn Alden** - Macro strategy, Bitcoin, fiscal policy
- **Russell Napier** - Financial history, inflation regimes
- **Jeff Snider** - Eurodollar system, monetary plumbing
- **Michael Howell** - Global liquidity, capital flows

## License

MIT
