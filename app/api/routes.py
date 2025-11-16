from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import FileResponse, JSONResponse
from typing import List, Optional
import os
import uuid
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

from app.models.schemas import ChatMessage, ChatResponse, UploadResponse
from app.core.pdf_parser import PDFParser
from app.core.pdf_filler import PDFFiller
from app.core.llm_service import LLMService
from app.utils.info_manager import InfoManager
from app.db.database import get_db, init_db
from app.db.models import FormCache, FormData, MissingFields
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


router = APIRouter()

# Initialize services
pdf_parser = PDFParser()
pdf_filler = PDFFiller()
llm_service = LLMService()
info_manager = InfoManager()

# Directory setup
UPLOAD_DIR = Path("./temp/uploads")
FILLED_DIR = Path("./temp/filled")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
FILLED_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(
    file: UploadFile = File(...),
    session_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Upload PDF form for analysis"""
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    
    # Generate session ID if not provided
    if not session_id:
        session_id = str(uuid.uuid4())
    
    # Save uploaded file
    form_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{form_id}_{file.filename}"
    
    with open(file_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)
    
    # Analyze PDF
    try:
        pdf_form = await pdf_parser.analyze_pdf(str(file_path), form_id)
        
        # Cache form analysis
        # Use model_dump() for Pydantic v2, dict() for v1
        fields_data = []
        if pdf_form.fields:
            try:
                fields_data = [f.model_dump() for f in pdf_form.fields]
            except AttributeError:
                fields_data = [f.dict() for f in pdf_form.fields]
        
        form_cache = FormCache(
            form_id=form_id,
            filename=file.filename,
            fields_data={"fields": fields_data},
            session_id=session_id
        )
        db.add(form_cache)
        await db.commit()
        
        detected_fields = []
        if pdf_form.fields:
            detected_fields = [f.field_name for f in pdf_form.fields]
        
        return UploadResponse(
            message=f"PDF uploaded and analyzed. Found {len(detected_fields)} fields.",
            form_id=form_id,
            detected_fields=detected_fields,
            session_id=session_id
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF analysis failed: {str(e)}")


@router.post("/chat", response_model=ChatResponse)
async def chat(
    message: ChatMessage,
    db: AsyncSession = Depends(get_db)
):
    """Chat endpoint for processing user messages and filling PDFs"""
    session_id = message.session_id or str(uuid.uuid4())
    
    try:
        # Step 0: LLM analyzes prompt and stores in cache
        print(f"DEBUG: Analyzing prompt: {message.message}")
        extracted_info = await llm_service.analyze_prompt(message.message, session_id)
        
        # Ensure extracted_info is a dict before updating
        if extracted_info is None:
            extracted_info = {}
        
        print(f"DEBUG: Extracted info from LLM: {extracted_info}")
        
        # Update info.json with extracted information
        if extracted_info:
            try:
                logger.debug(f"Updating info.json with extracted info: {extracted_info}")
                info_manager.update_info(extracted_info)
                print(f"DEBUG: Successfully updated info.json")
                logger.debug("Successfully updated info.json")
            except Exception as e:
                logger.error(f"Error updating info.json: {e}", exc_info=True)
                logger.error(f"Extracted info was: {extracted_info}")
                print(f"DEBUG: ERROR updating info.json: {e}")
                # Continue processing even if info update fails
        else:
            print(f"DEBUG: No extracted info to update")
        
        # Step 1 & 2: Get cached forms for this session and compare with info.json
        stmt = select(FormCache).where(FormCache.session_id == session_id)
        result = await db.execute(stmt)
        form_caches = result.scalars().all()
        
        # Ensure form_caches is iterable
        if form_caches is None:
            form_caches = []
        
        if not form_caches:
            return ChatResponse(
                message="Please upload a PDF form first using /upload endpoint.",
                session_id=session_id
            )
        
        all_missing_fields = []
        filled_files = []
        categorized_missing = {}  # Store categorized missing fields
        info_json = info_manager.load_info()
        
        # Track first form_id for download link
        first_form_id = None
        
        for form_cache in form_caches:
            form_id = form_cache.form_id
            fields_data = form_cache.fields_data.get("fields", [])
            
            # Ensure fields_data is a list
            if fields_data is None:
                fields_data = []
            
            if not fields_data:
                print(f"DEBUG: Skipping form {form_id} because stored fields_data is empty")
                logger.debug(f"Skipping form {form_id} because stored fields_data is empty")
                continue
            
            if first_form_id is None:
                first_form_id = form_id
            
            # Convert to PDFField objects
            from app.models.schemas import PDFField
            fields = []
            # Ensure fields_data is iterable
            if fields_data and isinstance(fields_data, (list, tuple)):
                for f in fields_data:
                    if f is None:
                        continue
                    try:
                        fields.append(PDFField(**f))
                    except Exception:
                        # Skip invalid fields
                        continue
            
            # Step 2: Compare fields with info.json to find missing
            logger.debug(f"Comparing {len(fields)} fields with info.json")
            comparison_result = await llm_service.compare_fields_with_info(fields, info_json)
            
            # Ensure comparison_result is a dict
            if comparison_result is None:
                logger.warning(f"Comparison result is None for form {form_id}")
                comparison_result = {}
            
            missing_fields = comparison_result.get("missing_fields", [])
            if missing_fields is None:
                missing_fields = []
            
            logger.debug(f"Missing fields from comparison: {len(missing_fields)}")
            logger.debug(f"Missing fields list: {missing_fields[:10] if missing_fields else []}")
            
            # Ensure missing_fields is iterable before extending
            if isinstance(missing_fields, list):
                all_missing_fields.extend(missing_fields)
            elif missing_fields:  # Handle other iterable types
                all_missing_fields.extend(list(missing_fields))
            
            # Store categorized missing fields for better formatting
            categorized = comparison_result.get("categorized_missing", {})
            if categorized is None:
                categorized = {}
            
            # Only iterate if categorized is a dict
            if isinstance(categorized, dict):
                for category, field_list in categorized.items():
                    if field_list is None:
                        field_list = []
                    if category not in categorized_missing:
                        categorized_missing[category] = []
                    # Ensure field_list is iterable before extending
                    if isinstance(field_list, list):
                        categorized_missing[category].extend(field_list)
                    elif field_list:  # Handle other iterable types
                        categorized_missing[category].extend(list(field_list))
            
            # Store missing fields in DB
            # Ensure missing_fields is iterable
            if missing_fields and isinstance(missing_fields, (list, tuple)):
                for missing_field in missing_fields:
                    missing_field_record = MissingFields(
                        session_id=session_id,
                        form_id=form_id,
                        field_name=missing_field,
                        field_type="text"
                    )
                    db.add(missing_field_record)
            
            # Step 3: Generate filling instructions and fill PDF
            if fields:
                print(f"DEBUG: Processing form {form_id} with {len(fields)} fields")
                logger.debug(f"Processing form {form_id} with {len(fields)} fields")
                filling_instructions = await llm_service.generate_filling_instructions(fields, info_json)
                
                # Ensure filling_instructions is a list
                if filling_instructions is None:
                    filling_instructions = []
                
                print(f"DEBUG: Generated {len(filling_instructions)} filling instructions")
                logger.debug(f"Generated {len(filling_instructions)} filling instructions")
                if filling_instructions:
                    print(f"DEBUG: Sample instruction: {filling_instructions[0]}")
                    logger.debug(f"Sample instruction: {filling_instructions[0]}")
                else:
                    print(f"DEBUG: WARNING - No filling instructions generated!")
                    print(f"DEBUG: Fields available: {[f.field_name for f in fields[:5]]}")
                    print(f"DEBUG: Info JSON keys: {list(info_json.keys())[:5]}")
                
                # Get original PDF path
                original_pdf = UPLOAD_DIR / f"{form_id}_{form_cache.filename}"
                
                print(f"DEBUG: Checking if PDF exists: {original_pdf.exists()}")
                print(f"DEBUG: Filling instructions count: {len(filling_instructions)}")
                
                if original_pdf.exists() and filling_instructions and len(filling_instructions) > 0:
                    output_pdf = FILLED_DIR / f"{form_id}_filled_{form_cache.filename}"
                    print(f"DEBUG: Starting PDF fill: {original_pdf} -> {output_pdf}")
                    logger.info(f"Filling PDF: {original_pdf} -> {output_pdf}")
                    
                    # Fill the PDF (run in thread pool for async compatibility)
                    import asyncio
                    await asyncio.to_thread(
                        pdf_filler.fill_pdf,
                        str(original_pdf),
                        str(output_pdf),
                        filling_instructions
                    )
                    
                    filled_files.append(str(output_pdf))
                    print(f"DEBUG: Successfully filled PDF: {output_pdf}")
                    logger.info(f"Successfully filled PDF: {output_pdf}")
                else:
                    if not original_pdf.exists():
                        print(f"DEBUG: ERROR - Original PDF not found: {original_pdf}")
                        logger.warning(f"Original PDF not found: {original_pdf}")
                    elif not filling_instructions:
                        print(f"DEBUG: ERROR - No filling instructions generated for form {form_id}")
                        logger.warning(f"No filling instructions generated for form {form_id}")
                    else:
                        print(f"DEBUG: ERROR - Empty filling instructions list for form {form_id}")
                        logger.warning(f"Empty filling instructions list for form {form_id}")
        
        await db.commit()
        
        # Step 4: Prepare formatted response
        response_message = ""
        
        # Check if any forms were actually filled
        actually_filled = any(Path(f).exists() and Path(f).stat().st_size > 0 for f in filled_files)
        
        # Format missing fields in a human-readable way
        # Ensure all_missing_fields is a list
        if all_missing_fields is None:
            all_missing_fields = []
        
        unique_missing = list(set(all_missing_fields)) if all_missing_fields else []
        
        logger.debug(f"Total missing fields found: {len(unique_missing)}")
        logger.debug(f"Missing fields: {unique_missing[:10]}")  # Log first 10
        logger.debug(f"Filled files: {filled_files}")
        logger.debug(f"Actually filled: {actually_filled}")
        
        # Check if we have any fields at all
        total_fields_count = sum(len(form_cache.fields_data.get("fields", [])) for form_cache in form_caches)
        logger.debug(f"Total fields detected across all forms: {total_fields_count}")
        
        if total_fields_count == 0:
            # No fields detected - PDF parsing issue
            response_message += "⚠️ **PDF Analysis:**\n\n"
            response_message += "The PDF was uploaded but no form fields were detected. "
            response_message += "This could mean:\n"
            response_message += "  • The PDF is a scanned image (needs OCR)\n"
            response_message += "  • The PDF doesn't have fillable form fields\n"
            response_message += "  • The form uses a non-standard format\n\n"
            response_message += "**You can still provide information** and I'll try to fill it, or describe what fields you need.\n\n"
        elif unique_missing:
            # There are missing fields
            # Filter out generic/unclear field names
            meaningful_fields = [
                f for f in unique_missing 
                if not (f.startswith("field_") or 
                       f.lower() in ["undefined", "undefined_2", "undefined_3", "undefined_4"] or
                       f in ["1", "2", "3", "Text", "Text2", "€", "€_2", "€_3", "€_4", "€_5", 
                             "€_6", "€_7", "€_8", "€_9", "€_10", "€_11", "€_12"])
            ]
            
            logger.debug(f"Meaningful fields after filtering: {len(meaningful_fields)}")
            logger.debug(f"Meaningful fields: {meaningful_fields[:10]}")
            
            if meaningful_fields:
                response_message += "📋 **Missing Information:**\n\n"
                
                fields_shown = False
                
                # Group by category if available
                if categorized_missing and isinstance(categorized_missing, dict):
                    category_labels = {
                        "personal_info": "👤 Personal Information",
                        "contact_info": "📞 Contact Details",
                        "employment_info": "💼 Employment Details",
                        "education_info": "🎓 Education Information",
                        "other": "📝 Other Information"
                    }
                    
                    for category, label in category_labels.items():
                        cat_field_list = categorized_missing.get(category)
                        if cat_field_list is not None and isinstance(cat_field_list, list):
                            cat_fields = [f for f in cat_field_list 
                                         if f in meaningful_fields]
                            if cat_fields:
                                fields_shown = True
                                response_message += f"**{label}:**\n"
                                for field in cat_fields[:10]:  # Limit to 10 per category
                                    # Clean up field names for display
                                    display_name = field.replace("_", " ").title()
                                    response_message += f"  • {display_name}\n"
                                if len(cat_fields) > 10:
                                    response_message += f"  ... and {len(cat_fields) - 10} more\n"
                                response_message += "\n"
                    
                    # Show remaining unclassified fields
                    classified = set()
                    if isinstance(categorized_missing, dict):
                        for fields_list in categorized_missing.values():
                            if fields_list is not None:
                                classified.update(fields_list)
                    
                    unclassified = [f for f in meaningful_fields if f not in classified]
                    if unclassified:
                        fields_shown = True
                        response_message += "**📝 Other Fields:**\n"
                        for field in unclassified[:15]:
                            display_name = field.replace("_", " ").title()
                            response_message += f"  • {display_name}\n"
                        if len(unclassified) > 15:
                            response_message += f"  ... and {len(unclassified) - 15} more\n"
                
                # Fallback: simple list if no categorization or no categorized fields shown
                if not fields_shown:
                    response_message += "The following information is still needed:\n\n"
                    for field in meaningful_fields[:20]:
                        display_name = field.replace("_", " ").title()
                        response_message += f"  • {display_name}\n"
                    if len(meaningful_fields) > 20:
                        response_message += f"\n... and {len(meaningful_fields) - 20} more fields.\n"
                
                if fields_shown or meaningful_fields:
                    response_message += "\n💡 You can provide this information in your next message, and I'll fill the forms automatically!"
            else:
                # No meaningful fields after filtering - likely all generic fields
                response_message += f"📋 **Form Analysis:**\n\n"
                response_message += f"The form was analyzed and found {len(unique_missing)} field(s). "
                response_message += "Most appear to be generic form elements.\n\n"
                response_message += "If there are specific fields you need to fill, please describe them in your message.\n\n"
        else:
            # No missing fields - all filled or no fields to fill
            if actually_filled:
                response_message += f"✅ Successfully filled {len(filled_files)} PDF form(s)!\n\n"
            elif total_fields_count > 0:
                response_message += "✅ All required information appears to be available and the form is ready!\n\n"
            else:
                response_message += "✅ Form processed. No fillable fields detected.\n\n"
        
        # Always provide download link if PDF exists (filled or original)
        filled_pdf_url = None
        if filled_files and first_form_id:
            # Use the first filled file's form_id
            filled_pdf_url = f"/download/{first_form_id}"
            logger.debug(f"Setting filled_pdf_url for filled PDF: {filled_pdf_url}")
        elif form_caches and first_form_id:
            # If no filled PDF but original exists, still provide link to original
            filled_pdf_url = f"/download/{first_form_id}"
            logger.debug(f"Setting filled_pdf_url for original PDF: {filled_pdf_url}")
        
        # Frontend will automatically add the download link if filled_pdf_url exists
        logger.debug(f"Final response - filled_pdf_url: {filled_pdf_url}, missing_fields count: {len(unique_missing)}")
        
        return ChatResponse(
            message=response_message,
            missing_fields=unique_missing,
            filled_pdf_url=filled_pdf_url,
            session_id=session_id
        )
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Chat processing error: {error_trace}")
        logger.error(f"Error type: {type(e).__name__}, Error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Chat processing failed: {str(e)}")


@router.get("/download/{form_id}")
async def download_filled_pdf(form_id: str):
    """Download filled PDF or original if filled doesn't exist"""
    # First try to find filled PDF
    filled_files = list(FILLED_DIR.glob(f"{form_id}_filled_*.pdf"))
    
    if filled_files:
        return FileResponse(
            path=str(filled_files[0]),
            filename=filled_files[0].name,
            media_type="application/pdf"
        )
    
    # If no filled PDF, try to find original
    original_files = list(UPLOAD_DIR.glob(f"{form_id}_*.pdf"))
    
    if original_files:
        return FileResponse(
            path=str(original_files[0]),
            filename=original_files[0].name,
            media_type="application/pdf"
        )
    
    raise HTTPException(status_code=404, detail="PDF not found")


@router.get("/info")
async def get_info():
    """Get current info.json content"""
    return info_manager.load_info()


@router.post("/info")
async def update_info(info_data: dict):
    """Update info.json manually"""
    updated = info_manager.update_info(info_data)
    return {"message": "Info updated", "data": updated}

