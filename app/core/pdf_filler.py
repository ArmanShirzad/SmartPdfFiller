import fitz  # PyMuPDF
from typing import List, Dict, Any
from app.models.schemas import PDFField
import os
import logging
from pathlib import Path
# ReportLab imports are optional - only needed if adding custom fonts
# from reportlab.pdfbase import pdfmetrics
# from reportlab.pdfbase.ttf import TTFont

logger = logging.getLogger(__name__)


class PDFFiller:
    """Engine for precisely filling PDF forms with handwriting-style fonts"""
    
    def __init__(self):
        self._load_handwriting_font()
    
    def _load_handwriting_font(self):
        """Load handwriting-style font if available"""
        # Default to standard font
        # To add custom handwriting font later:
        # 1. Add TTF file to project
        # 2. Uncomment reportlab imports
        # 3. Use pdfmetrics.registerFont() to register it
        self.font_name = "helv"  # Standard Helvetica
        self.handwriting_style = False
    
    def fill_pdf(
        self,
        input_pdf_path: str,
        output_pdf_path: str,
        fill_instructions: List[Dict[str, Any]]
    ) -> str:
        """Fill PDF form with provided instructions"""
        try:
            print(f"Filling PDF: {input_pdf_path} -> {output_pdf_path}")
            print(f"Received {len(fill_instructions)} instructions")
            
            if not fill_instructions:
                print("WARNING: No filling instructions provided!")
                return input_pdf_path
            
            doc = fitz.open(input_pdf_path)
            filled_count = 0
            
            for i, instruction in enumerate(fill_instructions):
                field_name = instruction.get("field_name")
                value = instruction.get("value_to_fill", "")
                position = instruction.get("position", {})
                font_size = instruction.get("font_size", 12)
                
                if not value or value in [None, "", "null"]:
                    print(f"Skipping instruction {i}: empty value for {field_name}")
                    continue
                
                page_num = position.get("page", 1)
                if isinstance(page_num, str):
                    try:
                        page_num = int(page_num)
                    except:
                        page_num = 1
                
                page_num = max(1, page_num) - 1  # 0-indexed, ensure >= 0
                x = position.get("x", 0)
                y = position.get("y", 0)
                
                print(f"Processing instruction {i}: {field_name} = {value} at page {page_num + 1}, pos ({x}, {y})")
                
                if page_num < len(doc) and page_num >= 0:
                    page = doc[page_num]
                    
                    # Get page dimensions for coordinate conversion
                    page_rect = page.rect
                    
                    # PyMuPDF uses bottom-left origin, but we often get top-left
                    # Convert if needed
                    pdf_y = page_rect.height - y  # Invert Y coordinate
                    
                    # Fill the field
                    # Option 1: Try to find and fill existing form field
                    widgets = page.widgets()
                    field_found = False
                    for widget in widgets:
                        if widget.field_name:
                            # Try exact match first
                            if field_name.lower() == widget.field_name.lower():
                                widget.field_value = str(value)
                                widget.update()
                                field_found = True
                                filled_count += 1
                                print(f"  ✓ Filled form field: {widget.field_name}")
                                break
                            # Try substring match
                            elif field_name.lower() in widget.field_name.lower() or widget.field_name.lower() in field_name.lower():
                                widget.field_value = str(value)
                                widget.update()
                                field_found = True
                                filled_count += 1
                                print(f"  ✓ Filled form field (fuzzy): {widget.field_name}")
                                break
                    
                    # Option 2: Insert text at position (for non-interactive PDFs)
                    if not field_found:
                        # Use text insertion with precise positioning
                        # Use Times New Roman 12pt as specified
                        font_size_adj = 12  # Fixed at 12pt
                        
                        # Insert text
                        point = fitz.Point(x, pdf_y)
                        
                        # Create text with slight rotation for realism (optional)
                        text_rotation = 0  # Can add slight rotation like -1 to 1 degrees
                        
                        try:
                            page.insert_text(
                                point,
                                str(value),
                                fontsize=font_size_adj,
                                fontname="times",  # Times New Roman
                                color=(0, 0, 0),  # Black
                                rotate=text_rotation
                            )
                            filled_count += 1
                            print(f"  ✓ Inserted text at position ({x}, {y})")
                        except Exception as e:
                            print(f"  ✗ Error inserting text: {e}")
                else:
                    print(f"  ✗ Invalid page number: {page_num + 1} (doc has {len(doc)} pages)")
            
            # Save filled PDF
            print(f"Saving filled PDF with {filled_count} fields filled")
            doc.save(output_pdf_path, incremental=False, encryption=fitz.PDF_ENCRYPT_KEEP)
            doc.close()
            
            print(f"Successfully filled PDF: {output_pdf_path}")
            return output_pdf_path
            
        except Exception as e:
            print(f"PDF filling error: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    def fill_with_precise_positioning(
        self,
        input_pdf_path: str,
        output_pdf_path: str,
        fields: List[PDFField],
        data: Dict[str, Any]
    ) -> str:
        """Fill PDF with precise field positioning from analyzed fields"""
        try:
            doc = fitz.open(input_pdf_path)
            
            for field in fields:
                field_name = field.field_name.lower()
                value = None
                
                # Find matching value in data
                for key, val in data.items():
                    if isinstance(val, dict):
                        for sub_key, sub_val in val.items():
                            if field_name in sub_key.lower() or sub_key.lower() in field_name:
                                value = sub_val
                                break
                    elif field_name in key.lower():
                        value = val
                        break
                
                if value is None:
                    continue
                
                position = field.position
                page_num = field.page_number - 1
                
                if page_num < len(doc):
                    page = doc[page_num]
                    page_rect = page.rect
                    
                    x = position.get("x", 0)
                    y = position.get("y", 0)
                    
                    # Convert coordinates (PyMuPDF uses bottom-left origin)
                    # If coordinates are from top-left, invert Y
                    pdf_y = page_rect.height - y if "y" in position else y
                    
                    # Try form field first
                    widgets = page.widgets()
                    filled = False
                    for widget in widgets:
                        if widget.field_name and field_name in widget.field_name.lower():
                            widget.field_value = str(value)
                            widget.update()
                            filled = True
                            break
                    
                    # If no form field, insert text
                    if not filled:
                        # Use Times New Roman 12pt as specified
                        font_size = 12  # Fixed at 12pt
                        point = fitz.Point(x, pdf_y)
                        
                        page.insert_text(
                            point,
                            str(value),
                            fontsize=font_size,
                            fontname="times",  # Times New Roman
                            color=(0, 0, 0)
                        )
            
            doc.save(output_pdf_path, incremental=False, encryption=fitz.PDF_ENCRYPT_KEEP)
            doc.close()
            
            return output_pdf_path
            
        except Exception as e:
            print(f"Precise PDF filling error: {e}")
            raise

