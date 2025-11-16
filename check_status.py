#!/usr/bin/env python3
"""Quick status check for Smart PDF Filler"""

import json
from pathlib import Path

print("=" * 50)
print("Smart PDF Filler - Status Check")
print("=" * 50)
print()

# Check info.json
info_path = Path("info.json")
if info_path.exists():
    with open(info_path) as f:
        info = json.load(f)
        print("📋 info.json Status:")
        personal = info.get('personalDetails', {})
        study = info.get('studyDetails', {})
        
        print(f"  Personal Details:")
        print(f"    - placeOfBirth: {personal.get('placeOfBirth', '❌ NOT SET')}")
        print(f"    - dateOfBirth: {personal.get('dateOfBirth', '❌ NOT SET')}")
        
        print(f"  Study Details:")
        print(f"    - matriculationNumber: {study.get('matriculationNumber', '❌ NOT SET')}")
        print()
else:
    print("❌ info.json not found\n")

# Check filled PDFs
filled_dir = Path("temp/filled")
if filled_dir.exists():
    pdfs = list(filled_dir.glob("*.pdf"))
    print(f"📄 Filled PDFs: {len(pdfs)}")
    if pdfs:
        print("  Recent files:")
        for pdf in sorted(pdfs, key=lambda p: p.stat().st_mtime, reverse=True)[:5]:
            size_kb = pdf.stat().st_size / 1024
            mtime = pdf.stat().st_mtime
            from datetime import datetime
            time_str = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
            print(f"    - {pdf.name} ({size_kb:.1f} KB, {time_str})")
    print()
else:
    print("📄 No filled PDFs yet (temp/filled/ doesn't exist)\n")

# Check uploaded PDFs
upload_dir = Path("temp/uploads")
if upload_dir.exists():
    pdfs = list(upload_dir.glob("*.pdf"))
    print(f"📤 Uploaded PDFs: {len(pdfs)}")
    if pdfs:
        for pdf in sorted(pdfs, key=lambda p: p.stat().st_mtime, reverse=True)[:3]:
            size_kb = pdf.stat().st_size / 1024
            print(f"    - {pdf.name} ({size_kb:.1f} KB)")
    print()

print("=" * 50)
print("💡 Tips:")
print("  - View logs: Check terminal where server is running")
print("  - Download PDFs: Click link in chat or check temp/filled/")
print("  - View full guide: See VIEW_OUTPUT.md")
print("=" * 50)

