import fitz  # PyMuPDF
import pdfplumber
from typing import List, Dict, Any, Optional
import json
from app.models.schemas import PDFField, PDFForm
from app.core.llm_service import LLMService
import os


class PDFParser:
    """Parser for analyzing PDF forms and extracting field information"""
    
    def __init__(self):
        self.llm_service = LLMService()
    
    async def analyze_pdf(self, pdf_path: str, form_id: str) -> PDFForm:
        """Analyze PDF and extract form structure"""
        fields = []
        
        print(f"DEBUG: analyze_pdf -> parsing {pdf_path}")
        
        # Check if PDF is scanned (needs OCR) early
        is_scanned = self._is_scanned_pdf(pdf_path)
        print(f"DEBUG: PDF scanned detection: {is_scanned}")
        
        # Method 1: Try to extract form fields using PyMuPDF
        fields_pymupdf = self._extract_with_pymupdf(pdf_path)
        print(f"DEBUG: _extract_with_pymupdf found {len(fields_pymupdf)} fields")
        fields.extend(fields_pymupdf)
        
        if not fields:
            fields_pdfplumber = self._extract_with_pdfplumber(pdf_path)
            print(f"DEBUG: _extract_with_pdfplumber found {len(fields_pdfplumber)} fields")
            fields.extend(fields_pdfplumber)
        
        # Use OCR only when needed (scanned PDF or no fields found)
        if not fields or is_scanned:
            print(f"DEBUG: Attempting OCR extraction (scanned={is_scanned}, fields_found={len(fields)})")
            fields_ocr = self._extract_with_ocr(pdf_path, use_easyocr=is_scanned)
            print(f"DEBUG: _extract_with_ocr found {len(fields_ocr)} fields")
            if fields_ocr:
                # If OCR found fields, use them (especially for scanned PDFs)
                if is_scanned or not fields:
                    fields = fields_ocr
                else:
                    # Merge OCR fields with existing fields
                    fields.extend(fields_ocr)
        
        if fields:
            print(f"DEBUG: Initial field count before LLM mapping: {len(fields)}")
            original_fields = list(fields)
            # Use model_dump() for Pydantic v2, dict() for v1
            try:
                fields_data = [f.model_dump() for f in fields]
            except AttributeError:
                fields_data = [f.dict() for f in fields]
            refined_fields = await self.llm_service.map_pdf_fields_to_code(
                json.dumps(fields_data, indent=2)
            )
            if refined_fields:
                print(f"DEBUG: LLM refined fields count: {len(refined_fields)}")
                # Ensure all required fields are present
                new_fields = []
                for f in refined_fields:
                    # Ensure page_number exists
                    if "page_number" not in f or f.get("page_number") is None:
                        # Try to extract from position if available
                        if "position" in f and isinstance(f["position"], dict):
                            page = f["position"].get("page", 1)
                            f["page_number"] = int(page) if page else 1
                        else:
                            f["page_number"] = 1
                    # Ensure position exists
                    if "position" not in f:
                        f["position"] = {"x": 0, "y": 0}
                    try:
                        new_fields.append(PDFField(**f))
                    except Exception as e:
                        print(f"Error creating refined PDFField: {e}, skipping field: {f.get('field_name', 'unknown')}")
                        continue
                if new_fields:
                    fields = new_fields
                else:
                    print("DEBUG: Refined fields were empty after validation, keeping original fields")
                    fields = original_fields
            else:
                print("DEBUG: LLM returned no refined fields, keeping original extraction")
                fields = original_fields
        else:
            print("DEBUG: No fields extracted from PDF using any method")
        
        from datetime import datetime
        print(f"DEBUG: analyze_pdf -> final field count: {len(fields)}")
        return PDFForm(
            form_id=form_id,
            filename=os.path.basename(pdf_path),
            fields=fields,
            total_pages=self._get_page_count(pdf_path),
            analyzed_at=datetime.now()
        )
    
    def _extract_with_pymupdf(self, pdf_path: str) -> List[PDFField]:
        """Extract form fields using PyMuPDF"""
        fields = []
        try:
            doc = fitz.open(pdf_path)
            for page_num, page in enumerate(doc):
                # Look for form fields
                widgets = page.widgets()
                for widget in widgets:
                    field_rect = widget.rect
                    fields.append(PDFField(
                        field_name=widget.field_name or f"field_{len(fields)}",
                        field_type=widget.field_type_string or "text",
                        position={
                            "x": field_rect.x0,
                            "y": field_rect.y0,
                            "width": field_rect.width,
                            "height": field_rect.height
                        },
                        page_number=page_num + 1,
                        required=not widget.field_flags & 2  # 2 = NoExport
                    ))
                
                # Look for text boxes and input areas by analyzing text positions
                # This is a heuristic approach for non-interactive PDFs
                text_dict = page.get_text("dict")
                for block in text_dict.get("blocks", []):
                    if "lines" in block:
                        for line in block["lines"]:
                            for span in line.get("spans", []):
                                text = span.get("text", "").strip()
                                # Detect potential form fields (blank lines, underscores, etc.)
                                if not text or text == "_" * len(text) or len(text) < 3:
                                    bbox = span["bbox"]
                                    fields.append(PDFField(
                                        field_name=f"field_{len(fields)}",
                                        field_type="text",
                                        position={
                                            "x": bbox[0],
                                            "y": bbox[1],
                                            "width": bbox[2] - bbox[0],
                                            "height": bbox[3] - bbox[1]
                                        },
                                        page_number=page_num + 1,
                                        required=True
                                    ))
            doc.close()
        except Exception as e:
            print(f"PyMuPDF extraction error: {e}")
        
        print(f"DEBUG: _extract_with_pymupdf returning {len(fields)} fields")
        return fields
    
    def _extract_with_pdfplumber(self, pdf_path: str) -> List[PDFField]:
        """Extract form fields using pdfplumber"""
        fields = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    # Extract tables (common in forms)
                    tables = page.extract_tables()
                    for table in tables:
                        for row_idx, row in enumerate(table):
                            for col_idx, cell in enumerate(row):
                                if cell and isinstance(cell, str):
                                    # Look for label-value patterns
                                    if ":" in cell or len(cell.strip()) < 20:
                                        # Potential form field
                                        # Estimate position based on table structure
                                        fields.append(PDFField(
                                            field_name=cell.strip(),
                                            field_type="text",
                                            position={
                                                "x": col_idx * 100,  # Approximate
                                                "y": row_idx * 30 + page_num * 800,
                                                "width": 150,
                                                "height": 20
                                            },
                                            page_number=page_num + 1,
                                            required=True
                                        ))
                    
                    # Extract text with positions
                    words = page.extract_words()
                    for word in words:
                        # Detect potential blank fields
                        if not word.get("text") or word.get("text").strip() == "":
                            fields.append(PDFField(
                                field_name=f"field_{len(fields)}",
                                field_type="text",
                                position={
                                    "x": word["x0"],
                                    "y": word["top"],
                                    "width": word["x1"] - word["x0"],
                                    "height": word["bottom"] - word["top"]
                                },
                                page_number=page_num + 1,
                                required=True
                            ))
        except Exception as e:
            print(f"pdfplumber extraction error: {e}")
        
        print(f"DEBUG: _extract_with_pdfplumber returning {len(fields)} fields")
        return fields
    
    def _is_scanned_pdf(self, pdf_path: str) -> bool:
        """Detect if PDF is scanned/image-based (has little or no extractable text)"""
        try:
            doc = fitz.open(pdf_path)
            total_text_length = 0
            total_images = 0
            page_count_to_check = min(3, len(doc))  # Check first 3 pages
            
            for page_num in range(page_count_to_check):
                page = doc[page_num]
                
                # Extract text
                text = page.get_text()
                total_text_length += len(text.strip())
                
                # Count images
                image_list = page.get_images()
                total_images += len(image_list)
            
            doc.close()
            
            # Heuristic: If very little text (<100 chars per page on average) 
            # but has images, likely scanned
            avg_text_per_page = total_text_length / page_count_to_check if page_count_to_check > 0 else 0
            is_scanned = avg_text_per_page < 100 and total_images > 0
            
            print(f"DEBUG: Scanned PDF check - avg_text_per_page: {avg_text_per_page:.1f}, images: {total_images}, is_scanned: {is_scanned}")
            return is_scanned
        except Exception as e:
            print(f"Error checking if PDF is scanned: {e}")
            return False
    
    def _extract_with_ocr(self, pdf_path: str, use_easyocr: bool = False) -> List[PDFField]:
        """Extract form fields using OCR (EasyOCR) or heuristic analysis"""
        fields = []
        
        # Use EasyOCR for scanned PDFs
        if use_easyocr:
            try:
                fields = self._extract_with_easyocr(pdf_path)
                if fields:
                    print(f"DEBUG: EasyOCR extraction found {len(fields)} fields")
                    return fields
            except Exception as e:
                print(f"EasyOCR extraction error: {e}, falling back to heuristic")
                import traceback
                traceback.print_exc()
        
        # Fallback to heuristic extraction
        return self._extract_with_ocr_heuristic(pdf_path)
    
    def _extract_with_easyocr(self, pdf_path: str) -> List[PDFField]:
        """Extract form fields using EasyOCR (for scanned PDFs)"""
        fields = []
        try:
            import easyocr
            from PIL import Image
            import io
            
            # Initialize EasyOCR reader (German + English for this use case)
            # This will download models on first run
            print("DEBUG: Initializing EasyOCR reader...")
            reader = easyocr.Reader(['de', 'en'], gpu=False)  # Use CPU mode for compatibility
            print("DEBUG: EasyOCR reader initialized")
            
            doc = fitz.open(pdf_path)
            
            # Common German form field labels to detect
            german_labels = [
                'name', 'vorname', 'nachname', 'datum', 'geburt', 'geburtsdatum',
                'adresse', 'strasse', 'hausnummer', 'plz', 'postleitzahl', 'ort', 'stadt',
                'telefon', 'email', 'e-mail', 'mobil', 'mobilnummer',
                'beruf', 'taetigkeit', 'arbeitgeber', 'beschäftigung',
                'unterschrift', 'datum', 'ort', 'stempel'
            ]
            
            for page_num, page in enumerate(doc):
                print(f"DEBUG: Processing page {page_num + 1} with EasyOCR...")
                
                # Render page to high-resolution image for better OCR
                mat = fitz.Matrix(2.0, 2.0)  # 2x zoom for better quality
                pix = page.get_pixmap(matrix=mat)
                
                # Convert to PIL Image
                img_data = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_data))
                
                # Convert PIL Image to numpy array for EasyOCR
                import numpy as np
                img_array = np.array(img)
                
                # Perform OCR with EasyOCR
                print(f"DEBUG: Running EasyOCR on page {page_num + 1}...")
                results = reader.readtext(img_array)
                
                print(f"DEBUG: EasyOCR found {len(results)} text blocks on page {page_num + 1}")
                
                # Process OCR results to find form fields
                for (bbox_points, text, confidence) in results:
                    if confidence < 0.5:  # Skip low confidence detections
                        continue
                    
                    text_lower = text.lower().strip()
                    
                    # Extract bounding box coordinates (convert from image coordinates to PDF coordinates)
                    # bbox_points is a list of 4 points: [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
                    x_coords = [point[0] for point in bbox_points]
                    y_coords = [point[1] for point in bbox_points]
                    x_min, x_max = min(x_coords), max(x_coords)
                    y_min, y_max = min(y_coords), max(y_coords)
                    
                    # Convert image coordinates back to PDF coordinates (divide by zoom factor)
                    pdf_x = x_min / 2.0
                    pdf_y = y_min / 2.0
                    pdf_width = (x_max - x_min) / 2.0
                    pdf_height = (y_max - y_min) / 2.0
                    
                    # Pattern 1: Detect labels (text ending with colon or known German labels)
                    if ':' in text or any(label in text_lower for label in german_labels):
                        label_text = text.replace(':', '').strip()
                        # Field position is estimated to the right of the label
                        fields.append(PDFField(
                            field_name=label_text,
                            field_type="text",
                            position={
                                "x": float(pdf_x + pdf_width + 10),
                                "y": float(pdf_y),
                                "width": 200.0,
                                "height": max(pdf_height * 1.5, 20.0)
                            },
                            page_number=page_num + 1,
                            required=True
                        ))
                
                # Also detect visual form fields (rectangles, boxes) using PyMuPDF drawings
                # This complements OCR text extraction
                drawings = page.get_drawings()
                for drawing in drawings:
                    if "rect" in drawing:
                        rect = drawing["rect"]
                        width = rect.width
                        height = rect.height
                        # Typical input field dimensions
                        if 30 < width < 500 and 8 < height < 60:
                            # Check if this rectangle isn't already covered by OCR detection
                            rect_center_x = rect.x0 + width / 2
                            rect_center_y = rect.y0 + height / 2
                            
                            # Avoid duplicates (check if similar position already exists)
                            is_duplicate = False
                            for existing_field in fields:
                                if existing_field.page_number == page_num + 1:
                                    existing_pos = existing_field.position
                                    distance = ((existing_pos.get("x", 0) - rect_center_x) ** 2 + 
                                               (existing_pos.get("y", 0) - rect_center_y) ** 2) ** 0.5
                                    if distance < 50:  # Too close, likely duplicate
                                        is_duplicate = True
                                        break
                            
                            if not is_duplicate:
                                fields.append(PDFField(
                                    field_name=f"field_{len(fields)}",
                                    field_type="text",
                                    position={
                                        "x": float(rect.x0),
                                        "y": float(rect.y0),
                                        "width": float(width),
                                        "height": float(height)
                                    },
                                    page_number=page_num + 1,
                                    required=True
                                ))
            
            doc.close()
            print(f"DEBUG: EasyOCR extraction completed, total fields: {len(fields)}")
            
        except ImportError:
            print("ERROR: easyocr not installed. Run: pip install easyocr")
            return []
        except Exception as e:
            print(f"EasyOCR extraction error: {e}")
            import traceback
            traceback.print_exc()
            return []
        
        return fields
    
    def _extract_with_ocr_heuristic(self, pdf_path: str) -> List[PDFField]:
        """Heuristic extraction for text-based PDFs (fallback method)"""
        fields = []
        try:
            doc = fitz.open(pdf_path)
            for page_num, page in enumerate(doc):
                # Try to extract text blocks that look like form fields
                text_dict = page.get_text("dict")
                
                # Look for text blocks with labels but empty values
                blocks = text_dict.get("blocks", [])
                for block in blocks:
                    if "lines" not in block:
                        continue
                    for line in block["lines"]:
                        for span in line.get("spans", []):
                            text = span.get("text", "").strip()
                            bbox = span.get("bbox", [0, 0, 0, 0])
                            
                            # Look for patterns like "Label: _____" or "Label:" followed by empty space
                            if ":" in text and len(text) < 50:
                                fields.append(PDFField(
                                    field_name=text.replace(":", "").strip(),
                                    field_type="text",
                                    position={
                                        "x": bbox[2] + 10,
                                        "y": bbox[1],
                                        "width": 150,
                                        "height": 20
                                    },
                                    page_number=page_num + 1,
                                    required=True
                                ))
                
                # Also detect drawing objects that might be form fields
                drawings = page.get_drawings()
                for drawing in drawings:
                    if "rect" in drawing:
                        rect = drawing["rect"]
                        width = rect.width
                        height = rect.height
                        if 50 < width < 400 and 10 < height < 50:
                            fields.append(PDFField(
                                field_name=f"field_{len(fields)}",
                                field_type="text",
                                position={
                                    "x": rect.x0,
                                    "y": rect.y0,
                                    "width": width,
                                    "height": height
                                },
                                page_number=page_num + 1,
                                required=True
                            ))
            
            doc.close()
            print(f"DEBUG: Heuristic OCR extraction found {len(fields)} potential fields")
        except Exception as e:
            print(f"Heuristic OCR extraction error: {e}")
        
        return fields
    
    def _get_page_count(self, pdf_path: str) -> int:
        """Get total page count of PDF"""
        try:
            doc = fitz.open(pdf_path)
            count = len(doc)
            doc.close()
            return count
        except:
            return 1

