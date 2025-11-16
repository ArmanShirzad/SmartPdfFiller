#!/bin/bash

# Smart PDF Filler Startup Script

echo "Starting Smart PDF Filler..."

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install/update dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Check for GROQ_API_KEY
if [ -z "$GROQ_API_KEY" ]; then
    echo "Warning: GROQ_API_KEY environment variable not set!"
    echo "Please set it with: export GROQ_API_KEY=your_key_here"
    echo ""
fi

# Create necessary directories
mkdir -p temp/uploads
mkdir -p temp/filled
mkdir -p temp/cache

# Run the application
echo "Starting server on http://localhost:8000"
python main.py

