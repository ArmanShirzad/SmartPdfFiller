# Architecture Overview

## System Design

Smart PDF Filler is built as a modular web application with the following architecture:

```
┌─────────────────┐
│   Frontend UI   │ (Chat Interface + PDF Upload)
└────────┬────────┘
         │ HTTP/REST
┌────────▼─────────────────────────────────┐
│         FastAPI Backend                  │
│  ┌────────────────────────────────────┐  │
│  │   API Routes (routes.py)           │  │
│  │   - /upload (PDF upload)          │  │
│  │   - /chat (Chat processing)        │  │
│  │   - /download (Get filled PDF)     │  │
│  └──────────┬─────────────────────────┘  │
│             │                              │
│  ┌──────────▼──────────────────────────┐  │
│  │   Middleware Pipeline               │  │
│  │   - Request processing              │  │
│  │   - File regeneration               │  │
│  └────────────────────────────────────┘  │
└────────┬──────────────────────────────────┘
         │
    ┌────┴─────────────────────────────┐
    │                                  │
┌───▼──────────┐           ┌──────────▼──────┐
│ Core Services│           │  Data Layer     │
├──────────────┤           ├─────────────────┤
│ PDF Parser   │           │ SQLite DB       │
│ PDF Filler   │           │ info.json       │
│ LLM Service  │           │ Temp Storage    │
│ Info Manager │           │ Cache           │
└──────┬───────┘           └─────────────────┘
       │
┌──────▼───────┐
│ Groq API     │ (LLM Inference)
│ - Llama 3.3  │
│ - Llama 4    │
│ - DeepSeek   │
│ - Vision     │
└──────────────┘
```

## Component Details

### 1. Frontend (`templates/index.html`)
- Modern chat interface with drag-and-drop PDF upload
- Real-time message display
- Missing field highlighting
- Download links for filled PDFs

### 2. API Layer (`app/api/routes.py`)
- **POST /api/upload**: Handles PDF upload, triggers analysis
- **POST /api/chat**: Processes user messages, fills PDFs
- **GET /api/download/{form_id}**: Serves filled PDF files
- **GET /api/info**: Returns current info.json
- **POST /api/info**: Updates info.json manually

### 3. PDF Parser (`app/core/pdf_parser.py`)
**Methods:**
1. **PyMuPDF extraction**: For interactive PDF forms with actual form fields
2. **pdfplumber extraction**: For text-based forms (heuristic approach)
3. **OCR extraction**: (Optional) For scanned forms

**Output:** Structured PDFForm object with field positions and types

### 4. PDF Filler (`app/core/pdf_filler.py`)
**Capabilities:**
- Fills interactive PDF form fields (widgets)
- Inserts text at precise coordinates for non-interactive PDFs
- Handles font sizing and positioning
- Supports multiple pages

**Precision Features:**
- Coordinate conversion (top-left ↔ bottom-left origin)
- Font size adjustment
- Optional text rotation for realism
- Black text color for visibility

### 5. LLM Service (`app/core/llm_service.py`)
**Functions:**
1. **analyze_prompt()**: Extracts structured data from user chat
2. **map_pdf_fields_to_code()**: Converts PDF analysis to structured fields
3. **compare_fields_with_info()**: Identifies missing information
4. **generate_filling_instructions()**: Creates precise filling coordinates

**Models Used:**
- `llama-3.3-70b-versatile`: Main model for analysis
- `llama-3.2-11b-vision-preview`: For vision tasks (if needed)

### 6. Info Manager (`app/utils/info_manager.py`)
- Manages `info.json` file structure
- Deep merges new data with existing
- Searches across all categories for field matching

### 7. Database (`app/db/`)
**Tables:**
- `form_cache`: Stores analyzed PDF form structures
- `form_data`: Temporary form field data
- `missing_fields`: Tracks fields that need user input

### 8. Cache (`app/core/cache.py`)
- File-based caching for prompt analysis
- MD5-hashed keys for efficient lookup
- Reduces redundant LLM API calls

## Processing Pipeline

### Upload Flow:
```
1. User uploads PDF
2. Save to temp/uploads/
3. PDF Parser analyzes structure
4. LLM refines field mapping
5. Cache form structure in DB
6. Return detected fields to user
```

### Chat Flow:
```
0. User sends message
1. LLM analyzes prompt → extract structured info
2. Update info.json with extracted data
3. For each uploaded PDF:
   a. Load cached form structure
   b. Compare fields with info.json
   c. Identify missing fields
   d. Generate filling instructions
   e. Fill PDF with available data
4. Return filled PDF + missing fields list
```

### Regeneration Flow:
```
1. User provides missing information
2. Pipeline repeats chat flow
3. Files regenerated with new data
4. Updated PDF returned
```

## Key Challenges & Solutions

### Challenge 1: PDF Form Field Detection
**Problem**: PDFs come in various formats (interactive, text-based, scanned)
**Solution**: Multi-method approach (PyMuPDF → pdfplumber → OCR)

### Challenge 2: Precise Field Positioning
**Problem**: Need exact (x, y) coordinates for text insertion
**Solution**: 
- Use PyMuPDF coordinate system
- Convert between coordinate systems
- Heuristic detection for non-interactive PDFs

### Challenge 3: Handwriting-Style Font
**Problem**: Make filled text look realistic
**Solution**: 
- Font size variation
- Optional text rotation
- Custom font support (can add handwriting TTF)

### Challenge 4: Field Matching
**Problem**: Match PDF field names with user-provided information
**Solution**: LLM-powered semantic matching with fuzzy comparison

## Configuration

### Environment Variables:
- `GROQ_API_KEY`: Required for LLM functionality
- `DATABASE_URL`: SQLite database path (default: `./temp/pdf_filler.db`)
- `CACHE_DIR`: Cache directory (default: `./temp/cache`)
- `UPLOAD_DIR`: Upload storage (default: `./temp/uploads`)
- `FILLED_DIR`: Filled PDF storage (default: `./temp/filled`)

### Model Configuration:
Edit `app/core/llm_service.py` to change:
- Default model: `llama-3.3-70b-versatile`
- Vision model: `llama-3.2-11b-vision-preview`
- Temperature settings

## Extensibility

### Adding New LLM Models:
1. Update `llm_service.py` with new model name
2. Modify prompts if needed
3. Test with new model

### Adding Handwriting Font:
1. Add TTF file to project
2. Update `pdf_filler.py` to load font
3. Use in `insert_text()` calls

### Adding OCR Support:
1. Enable `_extract_with_ocr()` in `pdf_parser.py`
2. Install Tesseract OCR
3. Configure pytesseract

## Performance Considerations

- **Caching**: Prompt analysis results are cached
- **Async**: All I/O operations are async
- **Thread Pool**: PDF filling runs in thread pool (CPU-bound)
- **Database**: SQLite for simplicity (upgrade to PostgreSQL for production)

## Security Notes

- File uploads are stored in temp directory
- No authentication (add for production)
- API keys should be in environment variables
- Validate PDF files (size, content)

## Future Enhancements

1. **Vision API**: For better PDF understanding
2. **Handwriting Font**: Add realistic handwriting TTF
3. **Batch Processing**: Handle multiple PDFs simultaneously
4. **Field Validation**: Validate filled data
5. **Template System**: Save and reuse form templates
6. **User Accounts**: Multi-user support
7. **PDF Editing**: More advanced PDF manipulation

