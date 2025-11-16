# LLM Workflow Documentation

## Current Workflow

### Stage 1: PDF Upload (`/api/upload`)
**LLM Request #1: `map_pdf_fields_to_code()`**
- **When**: After PDF is parsed for form fields
- **Input**: 
  - Full PDF field analysis JSON (can be 100-200+ fields)
  - Each field includes: name, type, position (x, y, width, height), page number
  - Example size: ~200 fields × ~100 chars = ~20KB+ JSON
- **Model**: `llama-3.1-8b-instant` ✅ (small, fast, 6K TPM limit)
- **Purpose**: Refine and map extracted fields to structured format
- **Token Limit**: 5,000 tokens (safety margin for 6K limit)
- **Output**: Refined field list
- **Status**: ✅ Optimized - truncated and compressed

### Stage 2: Chat Processing (`/api/chat`)

**LLM Request #2: `analyze_prompt()`**
- **When**: User sends a chat message
- **Input**: 
  - User's text message (typically short: 10-200 words)
- **Model**: `llama-3.1-8b-instant` ✅ (small, fast)
- **Purpose**: Extract structured info from user message
- **Token Limit**: 5,000 tokens
- **Output**: Categorized information (personal_info, contact_info, etc.)
- **Status**: ✅ Optimized - cached, small model, short prompts

**LLM Request #3: `compare_fields_with_info()`** ✅ **FIXED**
- **When**: For each uploaded PDF form
- **Input**: 
  - Top 100 meaningful fields (filters out `field_123`, `undefined`)
  - Relevant parts of info.json only (extracted based on field names)
  - Compressed JSON (truncated strings, limited nesting)
- **Model**: `llama-3.1-70b-versatile` ✅ (reliable, 12K TPM)
- **Purpose**: Compare fields with info.json to find missing data
- **Token Limit**: 10,000 tokens (safety margin)
- **Output**: Missing fields list, categorized missing fields
- **Status**: ✅ Optimized - filtered, compressed, cached, truncated

**LLM Request #4: `generate_filling_instructions()`** ✅ **FIXED**
- **When**: For each PDF form (if fields exist)
- **Input**: 
  - Top 80 meaningful fields (filters generic fields)
  - Relevant compressed info.json parts
- **Model**: `llama-3.1-70b-versatile` ✅ (reliable, 12K TPM)
- **Purpose**: Generate precise filling instructions with coordinates
- **Token Limit**: 10,000 tokens (safety margin)
- **Output**: Array of filling instructions
- **Status**: ✅ Optimized - filtered, compressed, cached, rate limited

## Problems Identified & Fixed

1. ✅ **Token Limits Exceeded**: Fixed - now respect model-specific limits (6K for 8b, 12K for 70b)
2. ✅ **Inefficient Model Usage**: Fixed - use 8b-instant for simple tasks, 70b for complex
3. ✅ **Too Much Context**: Fixed - extract only relevant info.json parts
4. ✅ **No Token Counting**: Fixed - pre-count and truncate if needed
5. ✅ **No Compression**: Fixed - compress JSON, filter fields, truncate
6. ✅ **NoneType Errors**: Fixed - all functions return safe defaults (empty lists/dicts)
7. ✅ **Model Selection**: Updated to use llama-3.1-70b-versatile (more reliable than 3.3)

## Solutions to Implement

1. ✅ Use smaller model for simple tasks (8b-instant)
2. ✅ Token counting and hard-capping
3. ✅ Compress/summarize large contexts
4. ✅ Send only relevant parts of info.json
5. ✅ Cache comparison results
6. ✅ Batch/chunk large requests
7. ✅ Rate limiting and retry logic

