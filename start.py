#!/usr/bin/env python3
"""
Alternative startup script for Smart PDF Filler
"""
import os
import sys
from pathlib import Path

# Ensure we're in the right directory
os.chdir(Path(__file__).parent)

# Check for API key
if not os.getenv("GROQ_API_KEY"):
    print("⚠️  Warning: GROQ_API_KEY environment variable not set!")
    print("Please set it with: export GROQ_API_KEY=your_key_here")
    print("\nContinuing anyway...\n")

# Create necessary directories
Path("./temp/uploads").mkdir(parents=True, exist_ok=True)
Path("./temp/filled").mkdir(parents=True, exist_ok=True)
Path("./temp/cache").mkdir(parents=True, exist_ok=True)

# Import and run
if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting Smart PDF Filler on http://localhost:8000")
    print("📄 Access the web interface at http://localhost:8000")
    print("💡 Make sure to set GROQ_API_KEY environment variable\n")
    
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

