# Contributing to Smart PDF Filler

## Setup for Development

1. Clone the repository
2. Create virtual environment: `python3 -m venv venv`
3. Activate: `source venv/bin/activate` (Linux/Mac) or `venv\Scripts\activate` (Windows)
4. Install dependencies: `pip install -r requirements.txt`
5. Set environment variable: `export GROQ_API_KEY=your_key_here`
6. Run: `python main.py` or `python start.py`

## Architecture

- **Backend**: FastAPI with async/await
- **PDF Processing**: PyMuPDF (fitz) for form filling, pdfplumber for text extraction
- **LLM**: Groq API with multiple model support
- **Database**: SQLite with SQLAlchemy async
- **Frontend**: Vanilla JavaScript with modern CSS

## Key Components

1. **PDF Parser** (`app/core/pdf_parser.py`): Analyzes PDF forms and extracts field structures
2. **PDF Filler** (`app/core/pdf_filler.py`): Fills PDF forms with precise positioning
3. **LLM Service** (`app/core/llm_service.py`): Groq API integration for intelligent analysis
4. **Info Manager** (`app/utils/info_manager.py`): Manages info.json for form data storage
5. **API Routes** (`app/api/routes.py`): REST API endpoints

## Testing

Test the application by:
1. Uploading a PDF form
2. Chatting with the agent to provide information
3. Downloading the filled PDF

## Notes

- PDF form field detection works best with interactive PDFs
- For non-interactive PDFs, heuristic methods are used
- Font positioning may need adjustment for different PDF formats

