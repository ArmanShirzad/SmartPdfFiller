#!/usr/bin/env python3
"""
Direct OCR test - tests OCR functionality without requiring LLM service
"""

import sys
from pathlib import Path
import fitz  # PyMuPDF

# Test file
SCANNED_PDF = "Erklaerung_ueber_Vordienstszeiten_Studentische_Beschaeftigte (1).pdf"

def test_scanned_detection():
    """Test if PDF is detected as scanned"""
    print("=" * 70)
    print(" Test 1: Scanned PDF Detection")
    print("=" * 70)
    
    pdf_path = SCANNED_PDF
    if not Path(pdf_path).exists():
        print(f"✗ FAIL: File not found: {pdf_path}")
        return False
    
    try:
        doc = fitz.open(pdf_path)
        total_text_length = 0
        total_images = 0
        page_count_to_check = min(3, len(doc))
        
        for page_num in range(page_count_to_check):
            page = doc[page_num]
            text = page.get_text()
            total_text_length += len(text.strip())
            image_list = page.get_images()
            total_images += len(image_list)
        
        doc.close()
        
        avg_text_per_page = total_text_length / page_count_to_check if page_count_to_check > 0 else 0
        is_scanned = avg_text_per_page < 100 and total_images > 0
        
        print(f"✓ File found: {pdf_path}")
        print(f"  Pages checked: {page_count_to_check}")
        print(f"  Avg text per page: {avg_text_per_page:.1f} chars")
        print(f"  Images found: {total_images}")
        print(f"  Detected as scanned: {is_scanned}")
        
        if is_scanned:
            print("✓ PASS: PDF correctly detected as scanned")
            return True
        else:
            print("✗ FAIL: PDF should be detected as scanned but wasn't")
            return False
            
    except Exception as e:
        print(f"✗ FAIL: Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_easyocr_import():
    """Test if EasyOCR can be imported"""
    print("\n" + "=" * 70)
    print(" Test 2: EasyOCR Import")
    print("=" * 70)
    
    try:
        import easyocr
        print(f"✓ PASS: EasyOCR imported successfully")
        print(f"  Version: {easyocr.__version__ if hasattr(easyocr, '__version__') else 'unknown'}")
        return True
    except ImportError as e:
        print(f"✗ FAIL: EasyOCR not installed")
        print(f"  Error: {e}")
        print(f"  Install with: pip install easyocr")
        return False
    except Exception as e:
        print(f"✗ FAIL: Error importing EasyOCR: {e}")
        return False

def test_easyocr_initialization():
    """Test EasyOCR reader initialization"""
    print("\n" + "=" * 70)
    print(" Test 3: EasyOCR Reader Initialization")
    print("=" * 70)
    
    try:
        import easyocr
        
        print("Initializing EasyOCR reader (this may download models on first run)...")
        print("  Languages: German (de) + English (en)")
        reader = easyocr.Reader(['de', 'en'], gpu=False)
        print("✓ PASS: EasyOCR reader initialized successfully")
        return True
    except ImportError:
        print("✗ FAIL: EasyOCR not installed")
        return False
    except Exception as e:
        print(f"✗ FAIL: Error initializing EasyOCR: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_ocr_extraction():
    """Test OCR extraction from PDF"""
    print("\n" + "=" * 70)
    print(" Test 4: OCR Extraction from PDF")
    print("=" * 70)
    
    pdf_path = SCANNED_PDF
    if not Path(pdf_path).exists():
        print(f"✗ FAIL: File not found: {pdf_path}")
        return False
    
    try:
        import easyocr
        from PIL import Image
        import io
        import numpy as np
        
        print("Initializing EasyOCR reader...")
        reader = easyocr.Reader(['de', 'en'], gpu=False)
        
        doc = fitz.open(pdf_path)
        page = doc[0]  # Test first page only
        
        print("Rendering page to image...")
        mat = fitz.Matrix(2.0, 2.0)
        pix = page.get_pixmap(matrix=mat)
        
        print("Converting to PIL Image...")
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        img_array = np.array(img)
        
        print("Running OCR (this may take a minute)...")
        results = reader.readtext(img_array)
        
        print(f"✓ PASS: OCR completed successfully")
        print(f"  Text blocks detected: {len(results)}")
        
        if len(results) > 0:
            print("\n  Sample detected text:")
            for i, (bbox, text, confidence) in enumerate(results[:5]):
                print(f"    {i+1}. '{text}' (confidence: {confidence:.2f})")
        
        doc.close()
        
        return len(results) > 0
        
    except ImportError:
        print("✗ FAIL: EasyOCR not installed")
        return False
    except Exception as e:
        print(f"✗ FAIL: Error during OCR: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all direct OCR tests"""
    print("\n" + "=" * 70)
    print(" PDF Filler - Direct OCR Tests")
    print("=" * 70)
    
    results = []
    
    # Test 1: Scanned detection
    result1 = test_scanned_detection()
    results.append(("Scanned Detection", result1))
    
    # Test 2: EasyOCR import
    result2 = test_easyocr_import()
    results.append(("EasyOCR Import", result2))
    
    if result2:
        # Test 3: Initialization
        result3 = test_easyocr_initialization()
        results.append(("EasyOCR Initialization", result3))
        
        if result3:
            # Test 4: OCR extraction
            result4 = test_ocr_extraction()
            results.append(("OCR Extraction", result4))
    
    # Summary
    print("\n" + "=" * 70)
    print(" Test Summary")
    print("=" * 70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nResults: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All direct OCR tests passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

