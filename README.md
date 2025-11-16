# Smart PDF Filler

An intelligent PDF form filling agent powered by LLM that analyzes PDF forms, extracts required fields, and fills them based on user chat interactions.

## Features

- Chat-based interface for PDF form filling
- Intelligent PDF form field detection and mapping
- LLM-powered analysis using Groq API (Llama 3, Llama 4, DeepSeek, etc.)
- Precise PDF field positioning with handwriting-style fonts
- Missing field detection and tracking
- Temp database for managing form data

## Setup

### Quick Start

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Set up environment variables:**
```bash
export GROQ_API_KEY=your_groq_api_key_here
```
Or create a `.env` file:
```
GROQ_API_KEY=your_groq_api_key_here
```

3. **Run the application:**
```bash
python main.py
```
Or use the startup script:
```bash
python start.py
```

4. **Access the web interface:**
Open your browser and go to `http://localhost:8000`

### Using Virtual Environment (Recommended)

```bash
# Create virtual environment
python3 -m venv venv

# Activate (Linux/Mac)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set API key
export GROQ_API_KEY=your_key_here

# Run
python main.py
```

## Project Structure

```
SmratPdfFiller/
├── main.py                 # FastAPI application entry point
├── app/
│   ├── __init__.py
│   ├── api/               # API endpoints
│   ├── core/              # Core business logic
│   │   ├── pdf_parser.py  # PDF form analysis
│   │   ├── pdf_filler.py  # PDF form filling
│   │   ├── llm_service.py # Groq LLM integration
│   │   └── cache.py       # Caching layer
│   ├── models/            # Pydantic models
│   ├── db/                # Database management
│   └── utils/             # Utility functions
├── static/                # Frontend static files
├── templates/             # HTML templates
├── temp/                  # Temporary file storage
└── info.json              # Form data storage
```

## Usage

1. **Upload PDF form(s):** Click the upload area or drag and drop PDF files
2. **Chat with the agent:** Provide information about the form fields (e.g., "My name is John Doe, email is john@example.com")
3. **Automatic processing:** The agent will:
   - Analyze the PDF form structure
   - Extract required fields
   - Compare with provided information
   - Identify missing fields
   - Fill the form with available data
4. **Download results:** Get the filled PDF and see which fields are still missing
5. **Provide missing info:** Continue chatting to provide missing information, and the form will be regenerated

## Workflow

```
User Upload PDF → LLM Analysis → Field Extraction → 
Info Comparison → Missing Field Detection → PDF Filling → 
Response with Filled PDF + Missing Fields List
```

When user provides missing info → Process repeats → Files regenerated

