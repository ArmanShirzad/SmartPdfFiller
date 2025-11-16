# Groq Model Selection Guide

## Model Comparison (Based on Groq Documentation)

### llama-3.1-8b-instant
- **TPM Limit**: 6,000 tokens per minute
- **Speed**: Very fast (~500ms)
- **Use Case**: Simple extraction, parsing, structured tasks
- **Cost**: Lowest
- **Quality**: Good for structured outputs

### llama-3.1-70b-versatile
- **Status**: ❌ DECOMMISSIONED - No longer available
- **Replacement**: Use `llama-3.3-70b-versatile` instead

### llama-3.3-70b-versatile
- **TPM Limit**: 12,000 tokens per minute
- **Speed**: Fast (~1-2s)
- **Use Case**: Complex matching, semantic understanding, best quality
- **Cost**: Medium-High
- **Quality**: Highest quality
- **Status**: ✅ Currently supported

### llama-3.2-11b-vision-preview
- **TPM Limit**: Varies
- **Use Case**: Vision tasks (if needed for PDF analysis)
- **Note**: Not currently used in main workflow

## Current Model Selection Strategy

### Stage 1: PDF Upload
- **Task**: `map_pdf_fields_to_code()`
- **Model**: `llama-3.1-8b-instant`
- **Reason**: Structured parsing task, doesn't need high complexity
- **Token Limit**: 5,000 tokens (safety margin)

### Stage 2: Chat Processing

#### Task 1: `analyze_prompt()`
- **Model**: `llama-3.1-8b-instant`
- **Reason**: Simple extraction from user message
- **Token Limit**: 5,000 tokens

#### Task 2: `compare_fields_with_info()`
- **Model**: `llama-3.3-70b-versatile`
- **Reason**: Complex semantic matching between fields and info.json
- **Token Limit**: 10,000 tokens
- **Note**: Updated from llama-3.1-70b (decommissioned)

#### Task 3: `generate_filling_instructions()`
- **Model**: `llama-3.3-70b-versatile`
- **Reason**: Needs to understand field-value matching and positioning
- **Token Limit**: 10,000 tokens
- **Note**: Updated from llama-3.1-70b (decommissioned)

## Token Limits by Model

| Model | TPM Limit | Our Safety Margin | Use Case |
|-------|-----------|-------------------|----------|
| llama-3.1-8b-instant | 6,000 | 5,000 | Simple tasks |
| llama-3.1-70b-versatile | 12,000 | 10,000 | Complex tasks |
| llama-3.3-70b-versatile | 12,000 | 10,000 | Complex tasks (fallback) |

## Optimization Summary

1. **Small Model (8b-instant)** for:
   - Prompt extraction
   - PDF field mapping
   - Any structured JSON output tasks

2. **Large Model (llama-3.3-70b-versatile)** for:
   - Field-to-info matching
   - Filling instruction generation
   - Complex semantic understanding
   - **Note**: Updated from llama-3.1-70b (decommissioned)

3. **Token Management**:
   - Pre-count before sending
   - Truncate if over limit
   - Compress context aggressively
   - Cache results to avoid resending

## Error Handling

All functions now:
- Return empty list/dict instead of None
- Check for None before processing
- Have fallback error handling
- Cache results to avoid repeated calls

