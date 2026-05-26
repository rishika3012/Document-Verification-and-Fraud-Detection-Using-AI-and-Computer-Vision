"""
Groq LLM Extractor
Sends raw OCR text to Groq (llama-3.3-70b) and extracts structured fields.
Acts as a smart fallback / correction layer on top of regex.
"""

import json
import re
import httpx

from config import settings

SYSTEM_PROMPT = """You are an expert document parser specializing in Indian government Aadhaar cards.

You will receive raw OCR text extracted from an Aadhaar card. The text may contain:
- Garbled characters from OCR noise
- Mixed scripts (Hindi/Devanagari, Gujarati, Malayalam, Tamil, Telugu, Kannada, Bengali, Punjabi/Gurmukhi, Marathi)
- Rotated side-text artifacts
- Partial words

Your job: extract exactly these fields and return ONLY valid JSON (no markdown, no explanation):

{
  "name": "<full English name of the cardholder, or null>",
  "name_local": "<name in regional script if visible, or null>",
  "dob": "<date of birth in DD/MM/YYYY format, or null>",
  "gender": "<MALE | FEMALE | TRANSGENDER | null>",
  "aadhaar_number": "<12-digit number, no spaces, or null>",
  "vid": "<16-digit VID if present, or null>",
  "address_snippet": "<partial address if visible, or null>",
  "language_detected": "<primary non-English script detected: hindi | gujarati | malayalam | tamil | telugu | kannada | bengali | punjabi | marathi | none>",
  "confidence": "<high | medium | low>",
  "notes": "<any important observations about text quality, tampering hints, or extraction issues>"
}

Rules:
- Aadhaar numbers are exactly 12 digits. Common OCR errors: O->0, l->1, I->1, S->5.
- Dates follow DD/MM/YYYY on Aadhaar cards.
- Names on Aadhaar are printed first in regional script, then in English. Extract the English one.
- If a field is not found or not confident, use null — do NOT guess.
- Return ONLY the JSON object. No preamble, no markdown fences.
"""


class GroqLLMExtractor:
    def __init__(
        self,
        api_key: str | None = None,
        api_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ):
        self.api_key = api_key if api_key is not None else settings.groq_api_key
        self.api_url = api_url or settings.groq_api_url
        self.model = model or settings.groq_model
        self.timeout_seconds = timeout_seconds or settings.groq_timeout_seconds
        self.temperature = temperature if temperature is not None else settings.groq_temperature
        self.max_tokens = max_tokens or settings.groq_max_tokens
        self.configured = bool(self.api_key)

    async def extract(self, eng_text: str, bilingual_text: str) -> dict:
        if not self.configured:
            return {}

        combined = f"""=== English OCR Output ===
{eng_text}

=== Bilingual OCR Output (Hindi/regional + English) ===
{bilingual_text}
"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(
                    self.api_url,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type":  "application/json",
                    },
                    json={
                        "model":       self.model,
                        "temperature": self.temperature,
                        "max_tokens":  self.max_tokens,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user",   "content": combined},
                        ],
                    },
                )
                response.raise_for_status()
                data = response.json()

            raw = data["choices"][0]["message"]["content"].strip()
            raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()
            parsed = json.loads(raw)

            # Normalise aadhaar_number
            if parsed.get("aadhaar_number"):
                parsed["aadhaar_number"] = re.sub(r"\D", "", str(parsed["aadhaar_number"]))
                if len(parsed["aadhaar_number"]) != 12:
                    parsed["aadhaar_number"] = None

            return parsed

        except httpx.HTTPStatusError as e:
            print(f"[LLM] Groq HTTP error {e.response.status_code}: {e.response.text[:200]}")
            return {}
        except json.JSONDecodeError as e:
            print(f"[LLM] JSON parse error: {e}")
            return {}
        except Exception as e:
            print(f"[LLM] Error: {e}")
            return {}
