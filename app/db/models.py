from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, Text
from sqlalchemy.sql import func
from app.db.database import Base


class FormCache(Base):
    """Cache for analyzed PDF forms"""
    __tablename__ = "form_cache"
    
    id = Column(Integer, primary_key=True, index=True)
    form_id = Column(String, unique=True, index=True)
    filename = Column(String)
    fields_data = Column(JSON)  # Stored as JSON
    session_id = Column(String, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class FormData(Base):
    """Temporary storage for form data"""
    __tablename__ = "form_data"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True)
    form_id = Column(String, index=True)
    field_name = Column(String)
    field_value = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class MissingFields(Base):
    """Track missing fields for forms"""
    __tablename__ = "missing_fields"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True)
    form_id = Column(String, index=True)
    field_name = Column(String)
    field_type = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

