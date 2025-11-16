"""
Token counting and management utilities for LLM requests
"""
import tiktoken
from typing import Dict, Any, List


class TokenCounter:
    """Count tokens for text to stay within limits"""
    
    def __init__(self, model: str = "gpt-4"):
        """Initialize token counter. Using GPT-4 encoding as approximation."""
        try:
            self.encoding = tiktoken.encoding_for_model(model)
        except:
            # Fallback to cl100k_base which is close
            self.encoding = tiktoken.get_encoding("cl100k_base")
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        return len(self.encoding.encode(text))
    
    def count_messages(self, messages: List[Dict[str, str]]) -> int:
        """Count tokens in message list"""
        total = 0
        for msg in messages:
            # Each message has overhead (~4 tokens)
            total += 4
            for key, value in msg.items():
                total += self.count_tokens(str(value))
        return total
    
    def truncate_text(self, text: str, max_tokens: int) -> str:
        """Truncate text to fit within token limit"""
        tokens = self.encoding.encode(text)
        if len(tokens) <= max_tokens:
            return text
        
        truncated_tokens = tokens[:max_tokens]
        return self.encoding.decode(truncated_tokens)


def compress_json(json_data: Dict[str, Any], max_size: int = 5000) -> Dict[str, Any]:
    """Compress JSON by removing nested structures and keeping only essential data"""
    compressed = {}
    
    for key, value in json_data.items():
        if isinstance(value, dict):
            # Recursively compress nested dicts
            compressed[key] = compress_json(value, max_size // 2)
        elif isinstance(value, list):
            # Limit list size
            compressed[key] = value[:10] if len(value) > 10 else value
        elif isinstance(value, str):
            # Truncate long strings
            if len(value) > 200:
                compressed[key] = value[:200] + "..."
            else:
                compressed[key] = value
        else:
            compressed[key] = value
    
    return compressed


def extract_relevant_fields(info_json: Dict[str, Any], field_names: List[str]) -> Dict[str, Any]:
    """Extract only relevant parts of info.json based on field names"""
    relevant = {}
    field_names_lower = [f.lower().replace("_", "").replace(" ", "") for f in field_names]
    
    # Common field mappings (variations to canonical names)
    field_mappings = {
        # Matriculation variations
        "matrikel": "matriculationNumber",
        "matrikelnr": "matriculationNumber",
        "matriculationnumber": "matriculationNumber",
        "matriculation_number": "matriculationNumber",
        # Birth date variations
        "geburtsdatum": "dateOfBirth",
        "dateofbirth": "dateOfBirth",
        "date_of_birth": "dateOfBirth",
        # Birth place variations
        "geburtsort": "placeOfBirth",
        "placeofbirth": "placeOfBirth",
        "place_of_birth": "placeOfBirth",
        # Other common fields
        "sozialversicherung": "socialSecurityNumber",
        "vorname": "firstName",
        "nachname": "lastName",
        "email": "email",
        "telefon": "phone",
        "adresse": "streetAndNumber",
        "plz": "postalCodeCity",
    }
    
    # Normalize field names for matching (remove spaces, underscores, case-insensitive)
    def normalize_name(name: str) -> str:
        return name.lower().replace("_", "").replace(" ", "").replace("-", "")
    
    # Extract relevant categories - check both new structure and old structure
    for category, data in info_json.items():
        if isinstance(data, dict):
            relevant[category] = {}
            for key, value in data.items():
                key_normalized = normalize_name(key)
                
                # Check if normalized key matches any normalized field name
                matches = False
                for field_name in field_names:
                    field_normalized = normalize_name(field_name)
                    # Direct match or substring match
                    if field_normalized in key_normalized or key_normalized in field_normalized:
                        matches = True
                        break
                    # Check via mappings
                    for variant, canonical in field_mappings.items():
                        if normalize_name(variant) in key_normalized and normalize_name(canonical) in field_normalized:
                            matches = True
                            break
                
                # Also check if key is a mapped field
                if key in field_mappings.values() or key in field_mappings:
                    matches = True
                
                # Check snake_case and camelCase variants
                if not matches:
                    # Convert field names to possible variants
                    for field_name in field_names:
                        field_normalized = normalize_name(field_name)
                        # Try converting to camelCase or snake_case
                        possible_keys = [
                            key_normalized,
                            normalize_name(field_mappings.get(field_normalized, "")),
                            normalize_name(field_mappings.get(key_normalized, ""))
                        ]
                        if any(field_normalized in pk or pk in field_normalized for pk in possible_keys if pk):
                            matches = True
                            break
                
                if matches and value is not None:
                    relevant[category][key] = value
    
    # Also check old structure locations (personal_info, other_info, etc.)
    old_structure_fields = {
        "personal_info": {
            "place_of_birth": ("personalDetails", "placeOfBirth"),
            "date_of_birth": ("personalDetails", "dateOfBirth"),
        },
        "other_info": {
            "matriculation_number": ("studyDetails", "matriculationNumber"),
        }
    }
    
    for old_category, mappings in old_structure_fields.items():
        if old_category in info_json and isinstance(info_json[old_category], dict):
            for old_key, (new_category, new_key) in mappings.items():
                if old_key in info_json[old_category]:
                    value = info_json[old_category][old_key]
                    # Check if this field is relevant
                    old_key_normalized = normalize_name(old_key)
                    for field_name in field_names:
                        field_normalized = normalize_name(field_name)
                        if field_normalized in old_key_normalized or old_key_normalized in field_normalized:
                            if new_category not in relevant:
                                relevant[new_category] = {}
                            relevant[new_category][new_key] = value
                            break
    
    return relevant


def summarize_field_list(fields: List[Dict[str, Any]], max_fields: int = 50) -> str:
    """Summarize large field list to reduce token usage"""
    import json
    if len(fields) <= max_fields:
        return json.dumps(fields, indent=2)
    
    # Group fields by type and take samples
    summary = f"Total fields: {len(fields)}\n\n"
    summary += f"Sample fields (first {max_fields}):\n"
    summary += json.dumps(fields[:max_fields], indent=2)
    summary += f"\n\n... ({len(fields) - max_fields} more fields with similar structure)"
    
    return summary

