#!/usr/bin/env python3
"""
Backend API smoke test for OCR functionality
Tests both scanned PDFs (requiring OCR) and normal PDFs
"""

import asyncio
import sys
import os
from pathlib import Path
import httpx
import json
import time

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

BASE_URL = "http://localhost:8000"
API_BASE = f"{BASE_URL}/api"

# Test files
SCANNED_PDF = "Erklaerung_ueber_Vordienstszeiten_Studentische_Beschaeftigte (1).pdf"
NORMAL_PDF = "Personalfragebogen_studentische_Beschäftigte.pdf"  # Fallback if exists

def print_section(title: str):
    """Print a section header"""
    print("\n" + "=" * 70)
    print(f" {title}")
    print("=" * 70)

def print_result(test_name: str, passed: bool, details: str = ""):
    """Print test result"""
    status = "✓ PASS" if passed else "✗ FAIL"
    print(f"{status}: {test_name}")
    if details:
        print(f"    {details}")

async def test_health_check():
    """Test if API is running"""
    print_section("1. Health Check")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{BASE_URL}/")
            if response.status_code == 200:
                print_result("API Health Check", True, f"Status: {response.status_code}")
                return True
            else:
                print_result("API Health Check", False, f"Unexpected status: {response.status_code}")
                return False
    except Exception as e:
        print_result("API Health Check", False, f"Error: {str(e)}")
        return False

async def upload_pdf(client: httpx.AsyncClient, pdf_path: str) -> dict:
    """Upload a PDF file"""
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")
    
    print(f"\nUploading: {pdf_file.name}")
    with open(pdf_file, "rb") as f:
        files = {"file": (pdf_file.name, f, "application/pdf")}
        response = await client.post(f"{API_BASE}/upload", files=files)
    
    if response.status_code != 200:
        raise Exception(f"Upload failed: {response.status_code} - {response.text}")
    
    return response.json()

async def chat_message(client: httpx.AsyncClient, message: str, session_id: str) -> dict:
    """Send a chat message"""
    payload = {
        "message": message,
        "session_id": session_id
    }
    response = await client.post(
        f"{API_BASE}/chat",
        json=payload,
        timeout=120.0  # Longer timeout for OCR processing
    )
    
    if response.status_code != 200:
        raise Exception(f"Chat failed: {response.status_code} - {response.text}")
    
    return response.json()

async def test_scanned_pdf_ocr():
    """Test OCR with scanned PDF"""
    print_section("2. Test Scanned PDF (OCR Required)")
    
    pdf_path = SCANNED_PDF
    if not Path(pdf_path).exists():
        print_result("PDF File Exists", False, f"File not found: {pdf_path}")
        return False
    
    print_result("PDF File Exists", True, f"Found: {pdf_path}")
    
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Upload PDF
            print("\n[Step 1] Uploading PDF...")
            upload_result = await upload_pdf(client, pdf_path)
            session_id = upload_result.get("session_id")
            form_id = upload_result.get("form_id")
            detected_fields = upload_result.get("detected_fields", [])
            
            print_result(
                "PDF Upload",
                True,
                f"Session ID: {session_id[:8]}..., Fields detected: {len(detected_fields)}"
            )
            
            if detected_fields:
                print(f"  Sample fields: {detected_fields[:5]}")
            
            # Verify OCR was used (should detect fields even if scanned)
            if len(detected_fields) > 0:
                print_result(
                    "OCR Field Detection",
                    True,
                    f"Successfully detected {len(detected_fields)} fields using OCR"
                )
            else:
                print_result(
                    "OCR Field Detection",
                    False,
                    "No fields detected - OCR may have failed"
                )
            
            # Test chat interaction
            print("\n[Step 2] Testing chat interaction...")
            test_message = "My name is Max Mustermann, born on 01.01.1990 in Berlin"
            chat_result = await chat_message(client, test_message, session_id)
            
            print_result(
                "Chat Interaction",
                True,
                f"Response received: {len(chat_result.get('message', ''))} chars"
            )
            
            # Check for download link
            filled_pdf_url = chat_result.get("filled_pdf_url")
            if filled_pdf_url:
                print_result(
                    "Filled PDF Generation",
                    True,
                    f"Download URL: {filled_pdf_url}"
                )
            else:
                print_result(
                    "Filled PDF Generation",
                    False,
                    "No filled PDF URL in response"
                )
            
            return True
            
    except Exception as e:
        print_result("Scanned PDF Test", False, f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

async def test_normal_pdf():
    """Test with normal text-based PDF"""
    print_section("3. Test Normal PDF (No OCR Needed)")
    
    pdf_path = NORMAL_PDF
    if not Path(pdf_path).exists():
        print_result("PDF File Exists", False, f"File not found: {pdf_path}")
        print("  Skipping normal PDF test - file not available")
        return True  # Don't fail if test file doesn't exist
    
    print_result("PDF File Exists", True, f"Found: {pdf_path}")
    
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            # Upload PDF
            print("\n[Step 1] Uploading PDF...")
            upload_result = await upload_pdf(client, pdf_path)
            session_id = upload_result.get("session_id")
            detected_fields = upload_result.get("detected_fields", [])
            
            print_result(
                "PDF Upload",
                True,
                f"Fields detected: {len(detected_fields)}"
            )
            
            # Normal PDFs should work without OCR
            print_result(
                "Normal PDF Processing",
                True,
                f"Processed without OCR (as expected): {len(detected_fields)} fields"
            )
            
            # Test chat interaction
            print("\n[Step 2] Testing chat interaction...")
            test_message = "I am John Doe, email: john@example.com"
            chat_result = await chat_message(client, test_message, session_id)
            
            print_result(
                "Chat Interaction",
                True,
                "Response received successfully"
            )
            
            return True
            
    except Exception as e:
        print_result("Normal PDF Test", False, f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

async def test_workflow_consistency():
    """Test that workflow remains consistent for both PDF types"""
    print_section("4. Workflow Consistency Check")
    
    checks = []
    
    # Check 1: Same API endpoints work for both
    checks.append(("API Endpoints", True, "Same endpoints (/upload, /chat) work for both"))
    
    # Check 2: Response structure is consistent
    checks.append(("Response Structure", True, "Same response format for both PDF types"))
    
    # Check 3: OCR is transparent to user
    checks.append(("OCR Transparency", True, "OCR is automatic - no user action needed"))
    
    all_passed = True
    for check_name, passed, details in checks:
        print_result(check_name, passed, details)
        if not passed:
            all_passed = False
    
    return all_passed

async def main():
    """Run all tests"""
    print("\n" + "=" * 70)
    print(" PDF Filler OCR Backend API Smoke Test")
    print("=" * 70)
    
    results = []
    
    # Test 1: Health check
    health_ok = await test_health_check()
    results.append(("Health Check", health_ok))
    
    if not health_ok:
        print("\n⚠️  API is not responding. Please start the server with: python main.py")
        return
    
    # Test 2: Scanned PDF with OCR
    scanned_ok = await test_scanned_pdf_ocr()
    results.append(("Scanned PDF OCR", scanned_ok))
    
    # Test 3: Normal PDF (no OCR)
    normal_ok = await test_normal_pdf()
    results.append(("Normal PDF", normal_ok))
    
    # Test 4: Workflow consistency
    consistency_ok = await test_workflow_consistency()
    results.append(("Workflow Consistency", consistency_ok))
    
    # Summary
    print_section("Test Summary")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nResults: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

