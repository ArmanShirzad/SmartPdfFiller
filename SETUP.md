# Setup Guide

## Prerequisites

- Python 3.8 or higher
- Groq API key (get it from https://console.groq.com/)

## Installation Steps

### 1. Clone or Navigate to Project Directory

```bash
cd /repos/SmratPdfFiller
```

### 2. Create Virtual Environment (Recommended)

```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Set Environment Variables

**Option 1: Export in terminal**
```bash
export GROQ_API_KEY=your_groq_api_key_here
```

**Option 2: Create .env file**
```bash
echo "GROQ_API_KEY=your_groq_api_key_here" > .env
```

**Option 3: Set for current session only**
```bash
GROQ_API_KEY=your_key python main.py
```

### 5. Run the Application

**Method 1: Direct Python**
```bash
python main.py
```

**Method 2: Using startup script**
```bash
python start.py
```

**Method 3: Using bash script (Linux/Mac)**
```bash
./run.sh
```

**Method 4: Using uvicorn directly**
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 6. Access the Application

Open your web browser and navigate to:
```
http://localhost:8000
```

## Troubleshooting

### Issue: "GROQ_API_KEY not set"
**Solution:** Make sure you've set the environment variable or created a .env file

### Issue: ModuleNotFoundError
**Solution:** Make sure all dependencies are installed: `pip install -r requirements.txt`

### Issue: Port already in use
**Solution:** Change the port in `main.py` or use: `uvicorn main:app --port 8001`

### Issue: PDF not filling correctly
**Solution:** 
- Ensure the PDF has interactive form fields (works best)
- For non-interactive PDFs, the system uses heuristic methods which may need adjustment
- Check the console logs for error messages

## Development Mode

For development with auto-reload:
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## Production Deployment

For production, use a production ASGI server like:
- Gunicorn with Uvicorn workers
- Docker containerization
- Cloud platforms (Heroku, AWS, etc.)

Example with Gunicorn:
```bash
pip install gunicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker
```

