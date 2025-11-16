"""
Middleware pipeline for request processing and file regeneration
"""
from typing import Dict, Any, List, Optional
from app.core.pdf_parser import PDFParser
from app.core.pdf_filler import PDFFiller
from app.core.llm_service import LLMService
from app.utils.info_manager import InfoManager
from app.models.schemas import PDFForm
import asyncio


class RequestPipeline:
    """Middleware pipeline for processing requests and regenerating files"""
    
    def __init__(self):
        self.pdf_parser = PDFParser()
        self.pdf_filler = PDFFiller()
        self.llm_service = LLMService()
        self.info_manager = InfoManager()
    
    async def process_request(
        self,
        prompt: str,
        session_id: str,
        form_ids: List[str]
    ) -> Dict[str, Any]:
        """
        Main pipeline: Process user request and regenerate filled PDFs
        
        Steps:
        0. LLM analyzes prompt → cache
        1. Parse PDF to code structure
        2. Compare fields with info.json → identify missing
        3. Generate filling instructions and fill PDF
        4. Return filled PDF + missing fields list
        """
        try:
            # Step 0: Analyze prompt with LLM and cache
            extracted_info = await self.llm_service.analyze_prompt(prompt, session_id)
            
            # Update info.json with extracted data
            if extracted_info:
                self.info_manager.update_info(extracted_info)
            
            # Load current info.json
            info_json = self.info_manager.load_info()
            
            results = {
                "filled_pdfs": [],
                "missing_fields": [],
                "updated_info": extracted_info
            }
            
            # Process each form
            for form_id in form_ids:
                # Step 1: Parse PDF (should be cached, but re-analyze if needed)
                # In production, load from cache/DB
                
                # Step 2: Compare fields with info.json
                # This would fetch cached form fields
                # For now, we'll use the LLM service to do the comparison
                
                # Step 3: Fill PDF and regenerate
                # This would be done in the routes
            
            return results
            
        except Exception as e:
            raise Exception(f"Pipeline processing error: {str(e)}")
    
    async def regenerate_files(
        self,
        session_id: str,
        form_ids: List[str],
        updated_info: Dict[str, Any]
    ) -> List[str]:
        """Regenerate filled PDFs with updated information"""
        # This would be called when user provides missing information
        filled_files = []
        
        # Logic to regenerate files with new info
        # Similar to process_request but with updated info.json
        
        return filled_files

