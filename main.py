from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pathlib import Path
import os
import logging

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,  # Changed to DEBUG to show all messages
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    force=True  # Force reconfiguration if already set
)
logger = logging.getLogger(__name__)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from app.api.routes import router
from app.db.database import init_db

# Create FastAPI app
app = FastAPI(title="Smart PDF Filler", version="1.0.0")

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api", tags=["api"])

# Serve static files
static_dir = Path("./static")
templates_dir = Path("./templates")

if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve main HTML page"""
    html_file = templates_dir / "index.html"
    if html_file.exists():
        with open(html_file, 'r') as f:
            return f.read()
    return """
    <html>
        <head><title>Smart PDF Filler</title></head>
        <body>
            <h1>Smart PDF Filler API</h1>
            <p>API is running. Use /api endpoints or access the web interface.</p>
            <p>Visit <a href="/static/index.html">/static/index.html</a> for the UI.</p>
        </body>
    </html>
    """


@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    logger.info("Starting application...")
    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Database initialization error: {e}", exc_info=True)
    
    # Ensure directories exist
    directories = ["./temp/uploads", "./temp/filled", "./temp/cache"]
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        logger.debug(f"Ensured directory exists: {directory}")
    
    logger.info("Application startup complete")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

