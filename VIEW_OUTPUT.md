# How to View Output

## 1. **Filled PDF Files**

### Via Web Interface:
- After the system fills a PDF, a download link appears in the chat response
- Click the "📥 Download Filled PDF" link to download directly

### Via Terminal:
```bash
# View all filled PDFs
ls -lh temp/filled/

# Open the most recent filled PDF (Linux)
ls -t temp/filled/*.pdf | head -1 | xargs xdg-open

# Open the most recent filled PDF (Mac)
ls -t temp/filled/*.pdf | head -1 | xargs open

# Copy to current directory
cp temp/filled/*.pdf ./
```

### Via Direct URL:
- If you know the `form_id`, access: `http://localhost:8000/api/download/{form_id}`
- Example: `http://localhost:8000/api/download/abc123-def456-...`

## 2. **Debug Logs & Terminal Output**

### Application Logs:
The server runs with logging enabled. Check your terminal where you ran `python start.py` or `uvicorn main:app`.

You'll see:
- `INFO` logs: Normal operations, requests
- `DEBUG` logs: Detailed field processing (if enabled)
- `ERROR` logs: Problems that occurred

### Key Log Messages to Watch For:

**When Uploading PDF:**
```
INFO: PDF analysis started
DEBUG: Comparing X fields with info.json
```

**When Processing Chat:**
```
DEBUG: Updating info.json with extracted info: {...}
DEBUG: Missing fields from comparison: X
DEBUG: Meaningful fields after filtering: X
```

**When Filling PDF:**
```
DEBUG: Generating filling instructions...
INFO: Successfully filled PDF
```

### View Logs in Real-Time:
```bash
# If running in background, check logs
tail -f app.log  # if logging to file
```

## 3. **Check info.json Updates**

See what information has been extracted and stored:

```bash
# View current info.json
cat info.json | jq  # requires jq, or just:
cat info.json

# Check specific fields
cat info.json | grep -A 2 "placeOfBirth"
cat info.json | grep -A 2 "matriculationNumber"
```

## 4. **Database State**

Check what forms are cached:

```bash
# Using sqlite3
sqlite3 temp/database.sqlite
.tables
SELECT form_id, filename, session_id FROM form_cache;
.exit
```

## 5. **Browser Developer Console**

Open browser DevTools (F12) and check:
- **Console tab**: JavaScript errors
- **Network tab**: API requests/responses
  - Look for `/api/chat` responses
  - Check the `filled_pdf_url` in the response JSON

## 6. **Quick Status Check Script**

Run this to see current status:
```bash
python3 << 'EOF'
import json
from pathlib import Path

print("=== Current Status ===\n")

# Check info.json
info_path = Path("info.json")
if info_path.exists():
    with open(info_path) as f:
        info = json.load(f)
        print("📋 info.json structure:")
        print(f"  - personalDetails keys: {list(info.get('personalDetails', {}).keys())}")
        print(f"  - studyDetails keys: {list(info.get('studyDetails', {}).keys())}")
        print(f"  - placeOfBirth: {info.get('personalDetails', {}).get('placeOfBirth', 'null')}")
        print(f"  - dateOfBirth: {info.get('personalDetails', {}).get('dateOfBirth', 'null')}")
        print(f"  - matriculationNumber: {info.get('studyDetails', {}).get('matriculationNumber', 'null')}")
        print()

# Check filled PDFs
filled_dir = Path("temp/filled")
if filled_dir.exists():
    pdfs = list(filled_dir.glob("*.pdf"))
    print(f"📄 Filled PDFs: {len(pdfs)}")
    for pdf in sorted(pdfs, key=lambda p: p.stat().st_mtime, reverse=True)[:5]:
        size_kb = pdf.stat().st_size / 1024
        print(f"  - {pdf.name} ({size_kb:.1f} KB)")
    print()
else:
    print("📄 No filled PDFs directory yet\n")

# Check uploaded PDFs
upload_dir = Path("temp/uploads")
if upload_dir.exists():
    pdfs = list(upload_dir.glob("*.pdf"))
    print(f"📤 Uploaded PDFs: {len(pdfs)}")
    for pdf in sorted(pdfs, key=lambda p: p.stat().st_mtime, reverse=True)[:5]:
        size_kb = pdf.stat().st_size / 1024
        print(f"  - {pdf.name} ({size_kb:.1f} KB)")
EOF
```

## 7. **Common Issues & Solutions**

### Issue: No download link appears
**Check:**
1. Terminal logs for errors during PDF filling
2. `temp/filled/` directory - is a file created?
3. Network tab in browser - does API return `filled_pdf_url`?

### Issue: PDF not filling correctly
**Check:**
1. Logs for "Filling instructions" to see what was generated
2. `info.json` to verify data was saved correctly
3. Compare field names in PDF vs `info.json` keys

### Issue: Fields still marked as missing
**Check:**
1. Terminal logs: `DEBUG: Missing fields from comparison:`
2. `info.json` structure matches expected format
3. Field name matching (spaces, camelCase, etc.)

## 8. **Enable More Verbose Logging**

Edit `main.py` and change logging level:

```python
logging.basicConfig(
    level=logging.DEBUG,  # Change from INFO to DEBUG
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

This will show much more detail about what's happening.

