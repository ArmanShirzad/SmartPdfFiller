import os
import json
import asyncio
from typing import List, Dict, Any, Optional, Tuple
import unicodedata
from groq import Groq
from app.models.schemas import PDFField, PDFForm
from app.core.cache import Cache
from app.core.token_utils import TokenCounter, compress_json, extract_relevant_fields


class LLMService:
    """Service for LLM interactions using Groq API"""
    
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY environment variable not set")
        
        self.client = Groq(api_key=self.api_key)
        self.cache = Cache()
        self.token_counter = TokenCounter()
        
        # Model selection based on task complexity and token limits
        # llama-3.1-8b-instant: Fast, 6K TPM limit, good for simple tasks
        # llama-3.3-70b-versatile: Best quality, 12K TPM, for complex matching (supported)
        # Alternative: llama-3.1-70b-versatile was decommissioned
        self.large_model = "llama-3.3-70b-versatile"  # Updated: use 3.3 as 3.1-70b is decommissioned
        self.small_model = "llama-3.1-8b-instant"  # For simple tasks, faster & cheaper (6K TPM)
        self.model = self.large_model  # Default
        self.vision_model = "llama-3.2-11b-vision-preview"
        
        # Token limits per model (Groq limits vary by model)
        # llama-3.1-8b-instant: 6,000 TPM
        # llama-3.3-70b-versatile: 12,000 TPM (active)
        # llama-3.1-70b-versatile: 12,000 TPM (decommissioned - use 3.3 instead)
        self.max_tokens_per_request_small = 5000  # For 8b-instant (safety margin)
        self.max_tokens_per_request_large = 10000  # For 70b models (safety margin)
        self.max_output_tokens = 2048
    
    async def analyze_prompt(self, prompt: str, session_id: str) -> Dict[str, Any]:
        """Analyze user prompt and extract form-related information"""
        cache_key = f"prompt_{session_id}_{hash(prompt)}"
        cached = self.cache.get(cache_key)
        if cached:
            return cached.get("value", {})
        
        # Use smaller model for simple extraction task
        # Map to actual info.json structure
        system_prompt = """Extract structured info from user message. Return JSON matching info.json structure.
IMPORTANT: Extract ALL information mentioned, even if just a number or value with a label.
Examples:
- "Sozialversicherungsnummer 1234165456" → {"socialSecurityNumber": "1234165456"}
- "Telefon 0157 1234567" → {"personalDetails": {"phone": "0157 1234567"}}
- "E-Mail arman@example.com" → {"personalDetails": {"email": "arman@example.com"}}
Return JSON with:
{
  "personalDetails": {"phone": "...", "email": "...", "placeOfBirth": "...", "dateOfBirth": "...", ...},
  "studyDetails": {"matriculationNumber": "...", ...},
  "socialSecurityNumber": "...",
  "contact_info": {},
  "employment_info": {},
  "education_info": {}
}
Map field names:
- Sozialversicherungsnummer / social security number → socialSecurityNumber (top level)
- Telefon / phone → personalDetails.phone
- E-Mail / email → personalDetails.email
- place of birth → personalDetails.placeOfBirth
- date of birth → personalDetails.dateOfBirth
- matriculation number / MatrikelNr → studyDetails.matriculationNumber"""
        
        user_prompt = f"""User message: "{prompt}"

Extract ALL mentioned information. Look for patterns like:
- "Sozialversicherungsnummer 123456" → extract "123456" as socialSecurityNumber
- "Telefon 0157 1234567" → extract "0157 1234567" as personalDetails.phone
- "E-Mail arman@example.com" → extract "arman@example.com" as personalDetails.email

Return JSON matching info.json structure. Extract values even if they appear after labels."""
        
        # Check token count (using small model limit)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        token_count = self.token_counter.count_messages(messages)
        
        if token_count > self.max_tokens_per_request_small:
            user_prompt = self.token_counter.truncate_text(user_prompt, self.max_tokens_per_request_small - 100)
        
        try:
            response = self.client.chat.completions.create(
                model=self.small_model,  # Use smaller, faster model
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=self.max_output_tokens
            )
            
            result = json.loads(response.choices[0].message.content)
            if result is None:
                result = {}
            
            self.cache.set(cache_key, result)
            return result
            
        except Exception as e:
            print(f"LLM analysis error: {e}")
            return {}
    
    async def map_pdf_fields_to_code(self, pdf_analysis: str) -> List[Dict[str, Any]]:
        """Map PDF form fields to structured code parameters"""
        # Cache key based on analysis hash
        cache_key = f"pdf_map_{hash(pdf_analysis[:1000])}"
        cached = self.cache.get(cache_key)
        if cached:
            return cached.get("value", {}).get("fields", [])
        
        system_prompt = "Analyze PDF fields. Return JSON: {fields: [{field_name, field_type, position: {x,y,page}, page_number, required}]}"
        
        # Compress large analysis (using small model limit)
        max_analysis_tokens = self.max_tokens_per_request_small - 500  # Reserve for system + structure
        if self.token_counter.count_tokens(pdf_analysis) > max_analysis_tokens:
            # Truncate to fit
            pdf_analysis = self.token_counter.truncate_text(pdf_analysis, max_analysis_tokens)
        
        user_prompt = f"Fields:\n{pdf_analysis}\nReturn JSON with 'fields' array."
        
        try:
            response = self.client.chat.completions.create(
                model=self.small_model,  # Use smaller model - this is structured parsing
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
                max_tokens=self.max_output_tokens
            )
            
            result = json.loads(response.choices[0].message.content)
            if result is None:
                return []
            
            fields = result.get("fields", [])
            if fields is None:
                fields = []
            
            # Cache result
            self.cache.set(cache_key, {"fields": fields})
            return fields
            
        except Exception as e:
            print(f"PDF mapping error: {e}")
            return []
    
    async def compare_fields_with_info(self, fields: List[PDFField], info_json: Dict[str, Any]) -> Dict[str, Any]:
        """Compare PDF form fields with info.json to find missing information
        
        Returns dict with:
        - missing_fields: List of truly missing field names
        - matched_fields: Dict mapping PDF fields to info.json paths
        - categorized_missing: Dict categorizing missing fields
        """
        # Create cache key
        fields_hash = hash(tuple((f.field_name, f.field_type) for f in fields[:50]))
        info_hash = hash(json.dumps(info_json, sort_keys=True))
        cache_key = f"compare_{fields_hash}_{info_hash}"
        cached = self.cache.get(cache_key)
        if cached:
            return cached.get("value", {})
        
        # Compress field list - only send meaningful fields
        meaningful_fields = [
            {"name": f.field_name, "type": f.field_type} 
            for f in fields 
            if not (f.field_name.startswith("field_") or f.field_name.lower() in ["undefined", "text", "€"])
        ]
        
        # Limit to top 100 fields
        if len(meaningful_fields) > 100:
            meaningful_fields = meaningful_fields[:100]
        
        # Extract only relevant parts of info.json
        field_names = [f.field_name for f in fields]
        relevant_info = extract_relevant_fields(info_json, field_names)
        
        # Compress info_json
        compressed_info = compress_json(relevant_info, max_size=3000)
        
        system_prompt = """Match PDF fields to info.json. Return: {missing_fields: [], matched_fields: {}, categorized_missing: {}}
Understand field name variations:
- "Placeofbirth", "Geburtsort", "place of birth" → placeOfBirth
- "Dateofbirth", "Geburtsdatum", "date of birth" → dateOfBirth
- "Matriculationnumber", "MatrikelNr", "matriculation number" → matriculationNumber
Match semantically and recognize these variations."""
        
        fields_str = json.dumps(meaningful_fields, indent=1)
        info_str = json.dumps(compressed_info, indent=1)
        
        user_prompt = f"""PDF fields:\n{fields_str}\n\nAvailable info:\n{info_str}\n\n
Match PDF field names to info.json fields semantically. Consider:
- Field name variations (camelCase, spaces, German names)
- "Placeofbirth" matches "placeOfBirth"
- "Dateofbirth" matches "dateOfBirth"  
- "Matriculationnumber" matches "matriculationNumber"
Only mark as missing if the info is truly not available. Ignore generic 'field_123' names."""
        
        # Check and truncate if needed (using large model limit)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        token_count = self.token_counter.count_messages(messages)
        
        if token_count > self.max_tokens_per_request_large:
            # Truncate info_str more aggressively
            max_info_tokens = self.max_tokens_per_request_large - self.token_counter.count_tokens(fields_str) - 200
            info_str_truncated = self.token_counter.truncate_text(info_str, max_info_tokens)
            user_prompt = f"PDF fields:\n{fields_str}\n\nAvailable info:\n{info_str_truncated}\n\nMatch semantically."
        
        try:
            response = self.client.chat.completions.create(
                model=self.large_model,  # Use large model for complex matching
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=self.max_output_tokens
            )
            
            result = json.loads(response.choices[0].message.content)
            if result is None:
                return {
                    "missing_fields": [],
                    "matched_fields": {},
                    "categorized_missing": {}
                }
            
            # Ensure all required keys exist
            if "missing_fields" not in result:
                result["missing_fields"] = []
            if "matched_fields" not in result:
                result["matched_fields"] = {}
            if "categorized_missing" not in result:
                result["categorized_missing"] = {}
            
            # Cache result
            self.cache.set(cache_key, result)
            return result
            
        except Exception as e:
            print(f"Field comparison error: {e}")
            # Fallback: return empty result
            return {
                "missing_fields": [],
                "matched_fields": {},
                "categorized_missing": {}
            }
    
    async def generate_filling_instructions(self, fields: List[PDFField], info: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate precise instructions for filling PDF fields"""
        print(f"DEBUG: generate_filling_instructions called with {len(fields)} fields")
        
        # Cache key
        fields_hash = hash(tuple((f.field_name, str(f.position)) for f in fields[:50]))
        info_hash = hash(json.dumps(info, sort_keys=True))
        cache_key = f"instructions_{fields_hash}_{info_hash}"
        cached = self.cache.get(cache_key)
        if cached:
            print(f"DEBUG: Using cached instructions: {len(cached.get('value', {}).get('instructions', []))}")
            return cached.get("value", {}).get("instructions", [])
        
        # Only include fields that likely have matches
        meaningful_fields = [
            {"name": f.field_name, "type": f.field_type, "position": f.position}
            for f in fields
            if not f.field_name.startswith("field_") and f.field_name.lower() not in ["undefined", "text"]
        ]
        
        print(f"DEBUG: Filtered to {len(meaningful_fields)} meaningful fields")
        
        # Limit fields
        if len(meaningful_fields) > 80:
            meaningful_fields = meaningful_fields[:80]
        
        # Extract relevant info
        field_names = [f.field_name for f in fields]
        relevant_info = extract_relevant_fields(info, field_names)
        compressed_info = compress_json(relevant_info, max_size=2000)
        
        fields_str = json.dumps(meaningful_fields, indent=1)
        info_str = json.dumps(compressed_info, indent=1)
        
        system_prompt = """Generate PDF filling instructions. Return JSON with instructions array.
Each instruction must have:
- field_name: exact PDF field name
- value_to_fill: the actual value to write (not empty/null)
- position: {x: number, y: number, page: number}
- font_size: number (always use 12 for Times New Roman 12pt)

Only include fields where you have matching data in info.json.
Return: {"instructions": [{"field_name": "...", "value_to_fill": "...", "position": {"x": 0, "y": 0, "page": 1}, "font_size": 12}]}"""
        
        user_prompt = f"""PDF Fields to fill:\n{fields_str}\n\nAvailable Information:\n{info_str}\n\n
Match each PDF field to available data and generate filling instructions.
IMPORTANT:
- Only create instructions for fields where you have actual data (not null/empty)
- Use exact field names from PDF
- Include position coordinates (x, y, page) from field data
- Map field names semantically (e.g., "Sozialversicherungsnummer" -> socialSecurityNumber)
- If no data available for a field, do NOT include it in instructions"""
        
        # Check tokens (using large model limit)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        token_count = self.token_counter.count_messages(messages)
        
        if token_count > self.max_tokens_per_request_large:
            # Further compress
            max_info_tokens = self.max_tokens_per_request_large - self.token_counter.count_tokens(fields_str) - 200
            info_str = self.token_counter.truncate_text(info_str, max_info_tokens)
            user_prompt = f"Fields:\n{fields_str}\n\nInfo:\n{info_str}\n\nMatch and fill."
        
        try:
            # Rate limiting: small delay
            await asyncio.sleep(0.5)
            
            response = self.client.chat.completions.create(
                model=self.large_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=self.max_output_tokens
            )
            
            result = json.loads(response.choices[0].message.content)
            print(f"DEBUG: LLM returned result: {result is not None}")
            if result is None:
                print("LLM returned None for filling instructions")
                return []
            
            instructions = result.get("instructions", [])
            print(f"DEBUG: Extracted {len(instructions) if instructions else 0} instructions from LLM response")
            if instructions is None:
                instructions = []
            
            # Validate instructions have required fields
            validated_instructions = []
            for inst in instructions:
                if not isinstance(inst, dict):
                    print(f"DEBUG: Skipping non-dict instruction: {inst}")
                    continue
                if "field_name" not in inst or "value_to_fill" not in inst:
                    print(f"DEBUG: Skipping invalid instruction (missing fields): {inst}")
                    continue
                if not inst.get("value_to_fill") or inst.get("value_to_fill") in [None, "", "null"]:
                    print(f"DEBUG: Skipping instruction with empty value: {inst.get('field_name')}")
                    continue
                
                # Ensure position exists
                if "position" not in inst:
                    inst["position"] = {"x": 0, "y": 0, "page": 1}
                elif not isinstance(inst["position"], dict):
                    inst["position"] = {"x": 0, "y": 0, "page": 1}
                
                # Ensure page is in position
                if "page" not in inst["position"]:
                    inst["position"]["page"] = 1
                
                validated_instructions.append(inst)
            
            if validated_instructions:
                print(f"DEBUG: Generated {len(validated_instructions)} valid filling instructions")
                print(f"DEBUG: Sample instruction: {validated_instructions[0]}")
            else:
                print(f"DEBUG: WARNING: No valid instructions after validation! Original had {len(instructions)}")
                print(f"DEBUG: Info JSON keys: {list(info.keys())}")
                print(f"DEBUG: Fields count: {len(fields)}")
                if instructions:
                    print(f"DEBUG: First invalid instruction: {instructions[0]}")
            
            # Fallback heuristic mapping for remaining fields
            fallback_instructions = self._fallback_fill_instructions(fields, info, existing=[inst["field_name"] for inst in validated_instructions])
            if fallback_instructions:
                print(f"DEBUG: Fallback produced {len(fallback_instructions)} instructions")
                validated_instructions.extend(fallback_instructions)
            else:
                print("DEBUG: Fallback produced no additional instructions")
            
            # Cache
            self.cache.set(cache_key, {"instructions": validated_instructions})
            return validated_instructions
            
        except Exception as e:
            print(f"Instruction generation error: {e}")
            fallback_only = self._fallback_fill_instructions(fields, info)
            if fallback_only:
                print(f"DEBUG: Using fallback-only instructions count: {len(fallback_only)}")
            return fallback_only

    def _fallback_fill_instructions(self, fields: List[PDFField], info: Dict[str, Any], existing: List[str] = None) -> List[Dict[str, Any]]:
        """Create fill instructions heuristically if LLM does not provide them"""
        if existing is None:
            existing = []
        existing_norm = {self._normalize(field_name) for field_name in existing}
        flat_info = {}
        self._flatten_info(info, flat_info)
        # Remove empty values
        flat_info = {k: v for k, v in flat_info.items() if v not in [None, "", "Unknown", "None"]}
        normalized_info = {self._normalize(k): v for k, v in flat_info.items()}
        alias_map = self._alias_map()
        alias_values = {}
        for alias, candidates in alias_map.items():
            for candidate in candidates:
                candidate_norm = self._normalize(candidate)
                if candidate_norm in normalized_info:
                    alias_values[alias] = normalized_info[candidate_norm]
                    break
        instructions = []
        for field in fields:
            norm_name = self._normalize(field.field_name)
            if norm_name in existing_norm:
                continue
            value = None
            if norm_name in alias_values:
                value = alias_values[norm_name]
            elif norm_name in normalized_info:
                value = normalized_info[norm_name]
            else:
                # Partial match search
                for info_key, info_value in normalized_info.items():
                    if not info_key:
                        continue
                    if info_key in norm_name or norm_name in info_key:
                        value = info_value
                        break
            if value in [None, "", "Unknown", "None"]:
                continue
            position = field.position if isinstance(field.position, dict) else {}
            if "x" not in position or "y" not in position:
                position = {"x": position.get("x", 0), "y": position.get("y", 0)}
            if "page" not in position:
                position["page"] = field.page_number or 1
            instructions.append({
                "field_name": field.field_name,
                "value_to_fill": str(value),
                "position": position,
                "font_size": field.font_size or 12  # Times New Roman 12pt default
            })
        return instructions

    def _normalize(self, text: str) -> str:
        if not text:
            return ""
        text = unicodedata.normalize("NFKD", text)
        text = "".join(c for c in text if not unicodedata.combining(c))
        text = text.replace("ß", "ss")
        return "".join(ch for ch in text.lower() if ch.isalnum())

    def _flatten_info(self, data: Any, flat: Dict[str, Any], prefix: str = ""):
        if isinstance(data, dict):
            for key, value in data.items():
                new_prefix = f"{prefix}.{key}" if prefix else key
                self._flatten_info(value, flat, new_prefix)
        else:
            flat[prefix] = data

    def _alias_map(self) -> Dict[str, List[str]]:
        return {
            "name": ["personalDetails.lastName", "personal_info.last_name"],
            "geburtsname": ["personalDetails.birthName"],
            "vorname": ["personalDetails.firstName"],
            "strassenr": ["personalDetails.streetAndNumber", "personal_info.address"],
            "plzort": ["personalDetails.postalCodeCity"],
            "telefon": ["personalDetails.phone", "personal_info.phone"],
            "email": ["personalDetails.email", "personal_info.email"],
            "geburtsdatum": ["personalDetails.dateOfBirth", "personal_info.date_of_birth"],
            "geburtsort": ["personalDetails.placeOfBirth", "personal_info.place_of_birth"],
            "staatsangehoerigkeit": ["personalDetails.nationality"],
            "krankenkasse": ["healthInsurance.insurerName"],
            "sozialversicherungsnummer": ["socialSecurityNumber", "employmentDetails.socialSecurityNumber"],
            "sozialversicherungsnummerfield": ["socialSecurityNumber"],
            "matrikelnr": ["studyDetails.matriculationNumber", "other_info.matriculation_number"],
            "matrikelnummer": ["studyDetails.matriculationNumber", "other_info.matriculation_number"],
            "fachrichtung": ["studyDetails.fieldOfStudy"],
            "beginnstudiums": ["studyDetails.startOfStudies"],
            "beginn des studiums": ["studyDetails.startOfStudies"],
            "anzahlfachsemester": ["studyDetails.numberOfSemesters"],
            "printedsignaturename": ["confirmation.printedSignatureName"],
            "geschlecht": ["personalDetails.sex"]
        }

