"""
Aadhaar Fraud Detection API
FastAPI backend — OCR + Regex + Groq LLM fusion pipeline
Clean single merged JSON — no internal source labels exposed to client.
"""

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from ocr_processor import AadhaarOCRProcessor, verhoeff_validate
from llm_extractor import GroqLLMExtractor
from fraud_detector import AadhaarFormatValidator, AadhaarFraudDetector, AadhaarValidityScorer

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_title,
    description=settings.app_description,
    version=settings.app_version,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if "*" in settings.frontend_urls else settings.frontend_urls,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Singletons ────────────────────────────────────────────────────────────────
ocr_processor    = AadhaarOCRProcessor()
llm_extractor    = GroqLLMExtractor(api_key=settings.groq_api_key)
format_validator = AadhaarFormatValidator()
fraud_detector   = AadhaarFraudDetector()
validity_scorer  = AadhaarValidityScorer()

ALLOWED_EXTENSIONS = settings.allowed_extensions
MAX_FILE_SIZE_MB   = settings.max_file_size_mb

# Internal-only LLM keys — never forwarded to client
_LLM_INTERNAL_KEYS = {"confidence", "notes", "language_detected", "_llm_error"}


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "ok", "service": "Aadhaar Fraud Detection API v2"}


@app.get("/health")
def health_check():
    return {
        "status":          "healthy",
        "groq_configured": bool(settings.groq_api_key),
        "groq_model":      settings.groq_model,
        "tesseract_langs": ocr_processor.available_langs,
    }


@app.post("/analyze")
async def analyze_aadhaar(file: UploadFile = File(...)):
    """
    Full pipeline:
      1. Validate upload
      2. OCR (multi-lang Tesseract) + Regex extraction
      3. Groq LLM extraction (parallel correction layer)
      4. Merge regex + LLM → single clean fields dict
      5. Verhoeff checksum validation on Aadhaar number
      6. CV format validation (QR, logo, layout, color bands)
      7. Face detection in photo region
      8. Weighted validity score (0-100)
      9. Fraud score calculation
     10. Return single unified clean JSON
    """
    # ── 1. Validate upload ────────────────────────────────────────────────────
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    content = await file.read()
    if len(content) > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File exceeds {MAX_FILE_SIZE_MB} MB limit.")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext or ".jpg") as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        # ── 2. OCR + Regex ────────────────────────────────────────────────────
        ocr_result = ocr_processor.process_document(tmp_path)

        # ── 3. LLM extraction ─────────────────────────────────────────────────
        llm_result = await llm_extractor.extract(
            eng_text=ocr_result["raw_text_eng"],
            bilingual_text=ocr_result["raw_text_bilingual"],
        )

        # ── 4. Merge: regex wins on conflict, LLM fills blanks ────────────────
        merged_fields = _merge_fields(ocr_result["structured_fields"], llm_result)

        # Promote aadhaar_number back into ocr_result for fraud scorer
        if merged_fields.get("aadhaar_number"):
            ocr_result["aadhaar_number"] = merged_fields["aadhaar_number"]
            ocr_result["aadhaar_valid"]  = True

        # ── 5. Verhoeff checksum ──────────────────────────────────────────────
        aadhaar_num      = merged_fields.get("aadhaar_number")
        verhoeff_valid   = bool(verhoeff_validate(aadhaar_num)) if aadhaar_num else False

        # ── 6 & 7. CV format + face detection ────────────────────────────────
        format_result = format_validator.validate_document_format(tmp_path)

        # ── 8. Validity score ─────────────────────────────────────────────────
        validity_result = validity_scorer.compute(
            merged_fields  = merged_fields,
            format_result  = format_result,
            ocr_result     = ocr_result,
            verhoeff_valid = verhoeff_valid,
        )

        # ── 9. Fraud score ────────────────────────────────────────────────────
        fraud_result = fraud_detector.calculate_fraud_score(
            ocr_result, format_result, tmp_path
        )

        # ── 10. Clean unified response ────────────────────────────────────────
        # Pull extra LLM-only fields that enrich the response (non-internal)
        language_detected = llm_result.get("language_detected") if llm_result else None
        llm_notes         = llm_result.get("notes")             if llm_result else None

        return JSONResponse(content={
            "success": True,

            # ── Extracted fields (clean, no source labels) ────────────────────
            "extracted_fields": {
                "name":            merged_fields.get("name"),
                "name_local":      merged_fields.get("name_local"),
                "dob":             merged_fields.get("dob"),
                "gender":          merged_fields.get("gender"),
                "aadhaar_number":  _fmt_aadhaar(aadhaar_num),
                "vid":             merged_fields.get("vid"),
                "address_snippet": merged_fields.get("address_snippet"),
                "language":        language_detected,
            },

            # ── Aadhaar number validation ─────────────────────────────────────
            "aadhaar_validation": {
                "number_found":       bool(aadhaar_num),
                "format_valid":       bool(ocr_result.get("aadhaar_valid", False)),
                "verhoeff_valid":     verhoeff_valid,
                "fully_valid":        bool(ocr_result.get("aadhaar_valid", False)) and verhoeff_valid,
            },

            # ── Document format checks ────────────────────────────────────────
            "format": {
                "qr_detected":      format_result["qr_detected"],
                "logo_detected":    format_result["logo_detected"],
                "proper_layout":    format_result["proper_layout"],
                "security_band":    format_result["security_features"],
                "quality_score":    round(format_result["quality_score"], 3),
                "blur_score":       round(format_result["blur_score"], 3),
                "format_score":     round(format_result["format_score"], 3),
            },

            # ── Face detection ────────────────────────────────────────────────
            "face": {
                "detected":    format_result["face_detected"],
                "count":       format_result["face_count"],
                "confidence":  format_result["face_confidence"],
            },

            # ── Text signals ──────────────────────────────────────────────────
            "text_signals": {
                "essential_elements_found": ocr_result["essential_elements_detected"],
                "essential_count":          len(ocr_result["essential_elements_detected"]),
                "has_government_text":      ocr_result["has_government_text"],
                "has_uidai_text":           ocr_result["has_uidai_text"],
            },

            # ── Validity score ────────────────────────────────────────────────
            "validity": {
                "score":        validity_result["validity_score"],
                "grade":        validity_result["validity_grade"],
                "field_scores": validity_result["field_scores"],
            },

            # ── Fraud score ───────────────────────────────────────────────────
            "fraud": {
                "fraud_score":      round(fraud_result["fraud_score"], 3),
                "is_fraudulent":    fraud_result["is_fraudulent"],
                "verdict":          "FAKE" if fraud_result["is_fraudulent"] else "REAL",
                "fraud_pct":        round(fraud_result["fraud_score"] * 100, 1),
                "component_scores": {
                    k: round(v, 3)
                    for k, v in fraud_result["component_scores"].items()
                },
            },

            # ── Raw OCR (for debugging — collapsible in frontend) ─────────────
            "raw_ocr": {
                "text_eng":       ocr_result["raw_text_eng"],
                "text_bilingual": ocr_result["raw_text_bilingual"],
                "text_length":    ocr_result["text_length"],
            },

            # ── LLM notes (informational only) ────────────────────────────────
            "llm_notes": llm_notes,
        })

    except HTTPException:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Processing error: {str(exc)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ── Helpers ───────────────────────────────────────────────────────────────────
def _merge_fields(regex_fields: dict, llm_fields: dict) -> dict:
    """
    Merge strategy:
      - Regex value wins if present and non-empty (more reliable for numbers/dates)
      - LLM fills any blank left by regex
      - Internal LLM keys (confidence, notes, _llm_error) are excluded from merged output
    """
    all_keys = set(regex_fields) | (set(llm_fields) - _LLM_INTERNAL_KEYS)
    merged   = {}
    for key in all_keys:
        r_val = regex_fields.get(key) or ""
        l_val = llm_fields.get(key)   or ""
        # For aadhaar_number: trust regex more (exact digit match)
        if key == "aadhaar_number":
            merged[key] = r_val if r_val else l_val
        else:
            merged[key] = r_val if r_val else l_val
    return merged


def _fmt_aadhaar(number: str | None) -> str | None:
    """Format 12-digit number as XXXX XXXX XXXX for display."""
    if not number or len(number) != 12:
        return number
    return f"{number[:4]} {number[4:8]} {number[8:]}"
