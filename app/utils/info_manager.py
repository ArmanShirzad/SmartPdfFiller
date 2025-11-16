import json
import os
import logging
from typing import Dict, Any, Optional
from pathlib import Path
from app.models.schemas import InfoJSON

# Set up logging
logger = logging.getLogger(__name__)

PLACEHOLDER_VALUES = {"fill", "fill please", "fill.", "fill!", "fill?", "fill it", "fill this"}


class InfoManager:
    """Manages info.json file for storing form data"""
    
    def __init__(self, info_path: str = "./info.json"):
        self.info_path = Path(info_path)
        self._ensure_file_exists()
    
    def _ensure_file_exists(self):
        """Ensure info.json file exists with default structure"""
        if not self.info_path.exists():
            default_info = {
                "personal_info": {},
                "contact_info": {},
                "employment_info": {},
                "education_info": {},
                "other_info": {}
            }
            self.save_info(default_info)
    
    def load_info(self) -> Dict[str, Any]:
        """Load info.json"""
        try:
            with open(self.info_path, 'r') as f:
                loaded_data = json.load(f)
                # Ensure all categories exist and are dicts
                default_categories = {
                    "personal_info": {},
                    "contact_info": {},
                    "employment_info": {},
                    "education_info": {},
                    "other_info": {}
                }
                # Merge with defaults to ensure structure
                if isinstance(loaded_data, dict):
                    for category, default_value in default_categories.items():
                        if category not in loaded_data:
                            loaded_data[category] = default_value.copy()
                        elif loaded_data[category] is None:
                            loaded_data[category] = default_value.copy()
                        elif not isinstance(loaded_data[category], dict):
                            # If it's not a dict, replace with default
                            loaded_data[category] = default_value.copy()
                    return loaded_data
                else:
                    return default_categories
        except Exception as e:
            logger.error(f"Error loading info.json: {e}", exc_info=True)
            return {
                "personal_info": {},
                "contact_info": {},
                "employment_info": {},
                "education_info": {},
                "other_info": {}
            }
    
    def save_info(self, info: Dict[str, Any]):
        """Save info.json"""
        try:
            if info is None:
                logger.warning("Attempted to save None as info.json, using default structure")
                info = {
                    "personal_info": {},
                    "contact_info": {},
                    "employment_info": {},
                    "education_info": {},
                    "other_info": {}
                }
            with open(self.info_path, 'w') as f:
                json.dump(info, f, indent=2)
            logger.debug(f"Successfully saved info.json")
        except Exception as e:
            logger.error(f"Error saving info.json: {e}", exc_info=True)
    
    def update_info(self, new_data: Dict[str, Any]):
        """Update info.json with new data, merging with existing"""
        logger.debug(f"update_info called with: {new_data}")
        
        if new_data is None:
            logger.warning("update_info received None, using empty dict")
            new_data = {}
        
        current_info = self.load_info()
        logger.debug(f"Current info loaded (keys): {list(current_info.keys()) if current_info else 'None'}")
        
        # Ensure current_info is a dict
        if current_info is None:
            logger.warning("Current info is None, initializing default structure")
            current_info = {}
        
        # Map old category names to new structure
        category_mapping = {
            "personal_info": "personalDetails",
            "contact_info": "personalDetails",  # Contact info goes in personalDetails
            "education_info": "studyDetails",
            "employment_info": "employmentDetails",
            "other_info": "other_info"
        }
        
        # Deep merge with field name normalization
        for category, data in new_data.items():
            if data is None:
                logger.debug(f"Skipping category '{category}' because data is None")
                continue
            
            try:
                # Map old category names to actual info.json structure
                target_category = category_mapping.get(category, category)
                
                # Handle field name mappings (normalize field names)
                normalized_data = {}
                field_name_mappings = {
                    "place_of_birth": "placeOfBirth",
                    "placeOfBirth": "placeOfBirth",
                    "place of birth": "placeOfBirth",
                    "date_of_birth": "dateOfBirth",
                    "dateOfBirth": "dateOfBirth",
                    "date of birth": "dateOfBirth",
                    "matriculation_number": "matriculationNumber",
                    "matriculationNumber": "matriculationNumber",
                    "matriculation number": "matriculationNumber"
                }
                
                if isinstance(data, dict):
                    for key, value in data.items():
                        if self._is_placeholder_value(value):
                            logger.debug(f"Skipping placeholder value for key '{key}' in category '{category}'")
                            continue
                        # Normalize key name
                        normalized_key = field_name_mappings.get(key, key)
                        normalized_data[normalized_key] = value
                else:
                    if self._is_placeholder_value(normalized_data):
                        logger.debug(f"Skipping placeholder data for category '{category}'")
                        continue
                    normalized_data = data
                
                # Handle top-level fields like socialSecurityNumber (can come from any category)
                if isinstance(normalized_data, dict):
                    if "socialSecurityNumber" in normalized_data:
                        value = normalized_data["socialSecurityNumber"]
                        if not self._is_placeholder_value(value) and value not in [None, ""]:
                            current_info["socialSecurityNumber"] = value
                            logger.debug(f"Set socialSecurityNumber: {value}")
                            print(f"DEBUG: Set socialSecurityNumber to: {value}")
                            # Remove from normalized_data to avoid double processing
                            normalized_data = {k: v for k, v in normalized_data.items() if k != "socialSecurityNumber"}
                
                # Handle nested structures (e.g., personalDetails.placeOfBirth)
                if target_category == "personalDetails" and isinstance(normalized_data, dict):
                    if "personalDetails" not in current_info:
                        current_info["personalDetails"] = {}
                    if current_info["personalDetails"] is None:
                        current_info["personalDetails"] = {}
                    
                    logger.debug(f"Merging into personalDetails: {normalized_data}")
                    for key, val in normalized_data.items():
                        if self._is_placeholder_value(val):
                            continue
                        current_info["personalDetails"][key] = val
                    
                    # Also copy to personal_info for backward compatibility
                    if "personal_info" not in current_info:
                        current_info["personal_info"] = {}
                    if current_info["personal_info"] is None:
                        current_info["personal_info"] = {}
                    # Map camelCase to snake_case for backward compat
                    for key, val in normalized_data.items():
                        snake_key = key[0].lower() + ''.join('_' + c.lower() if c.isupper() else c for c in key[1:])
                        if self._is_placeholder_value(val):
                            continue
                        current_info["personal_info"][snake_key] = val
                    
                elif target_category == "studyDetails" and isinstance(normalized_data, dict):
                    if "studyDetails" not in current_info:
                        current_info["studyDetails"] = {}
                    if current_info["studyDetails"] is None:
                        current_info["studyDetails"] = {}
                    
                    logger.debug(f"Merging into studyDetails: {normalized_data}")
                    for key, val in normalized_data.items():
                        if self._is_placeholder_value(val):
                            continue
                        current_info["studyDetails"][key] = val
                    
                    # Also handle matriculationNumber separately if it was in other_info
                    if "matriculationNumber" in normalized_data and not self._is_placeholder_value(normalized_data.get("matriculationNumber")):
                        if "other_info" in current_info and isinstance(current_info["other_info"], dict):
                            current_info["other_info"]["matriculation_number"] = normalized_data["matriculationNumber"]
                    
                elif category in current_info:
                    # Existing category
                    if current_info[category] is None:
                        current_info[category] = {}
                    
                    if isinstance(current_info[category], dict) and isinstance(normalized_data, dict):
                        logger.debug(f"Merging data into category '{category}': {normalized_data}")
                        for key, val in normalized_data.items():
                            if self._is_placeholder_value(val):
                                continue
                            current_info[category][key] = val
                    else:
                        if self._is_placeholder_value(normalized_data):
                            continue
                        current_info[category] = normalized_data
                else:
                    # New category
                    logger.debug(f"Adding new category '{category}': {normalized_data}")
                    if isinstance(normalized_data, dict):
                        current_info[category] = {k: v for k, v in normalized_data.items() if not self._is_placeholder_value(v)}
                    elif not self._is_placeholder_value(normalized_data):
                        current_info[category] = normalized_data
                    
            except Exception as e:
                logger.error(f"Error updating category '{category}': {e}", exc_info=True)
        
        self.save_info(current_info)
        logger.debug(f"Info updated successfully")
        return current_info
    
    def get_field_value(self, field_name: str) -> Optional[Any]:
        """Get value for a specific field name by searching all categories"""
        info = self.load_info()
        
        if info is None:
            return None
        
        field_lower = field_name.lower()
        for category, data in info.items():
            if data is None:
                continue
            if not isinstance(data, dict):
                continue
            for key, value in data.items():
                if field_lower in key.lower() or key.lower() in field_lower:
                    return value
        
        return None
    
    def merge_extracted_data(self, extracted_data: Dict[str, Any]) -> Dict[str, Any]:
        """Merge LLM-extracted data into info.json"""
        if extracted_data is None:
            extracted_data = {}
        return self.update_info(extracted_data)

    def _is_placeholder_value(self, value: Any) -> bool:
        if isinstance(value, str):
            return value.strip().lower() in PLACEHOLDER_VALUES
        return False

