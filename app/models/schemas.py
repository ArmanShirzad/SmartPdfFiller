from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class PDFField(BaseModel):
    """Represents a field in a PDF form"""
    field_name: str
    field_type: str  # text, checkbox, signature, date, etc.
    position: Dict[str, float]  # x, y coordinates
    page_number: int = 1  # Default to page 1 if not specified
    required: bool = True
    value: Optional[Any] = None
    font_size: Optional[float] = None
    font_family: Optional[str] = None


class PDFForm(BaseModel):
    """Represents a complete PDF form structure"""
    form_id: str
    filename: str
    fields: List[PDFField]
    total_pages: int
    analyzed_at: datetime


class ChatMessage(BaseModel):
    """Chat message from user"""
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    """Response from the agent"""
    message: str  # Human-readable formatted message
    missing_fields: List[str] = []  # Raw list for reference
    filled_pdf_url: Optional[str] = None
    session_id: str


class UploadResponse(BaseModel):
    """Response after PDF upload"""
    message: str
    form_id: str
    detected_fields: List[str]
    session_id: str


class InfoJSON(BaseModel):
    """Structure for info.json storage"""
    personal_info: Dict[str, Any] = {}
    contact_info: Dict[str, Any] = {}
    employment_info: Dict[str, Any] = {}
    education_info: Dict[str, Any] = {}
    other_info: Dict[str, Any] = {}


class FormData(BaseModel):
    """Extracted form data"""
    field_name: str
    field_value: Any
    confidence: float = 1.0

