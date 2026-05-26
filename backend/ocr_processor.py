"""
OCR Processor — Multi-language Tesseract + Regex field extraction
Supports: English, Hindi, Marathi, Gujarati, Malayalam, Tamil, Telugu, Kannada, Bengali, Punjabi
"""

import re
import subprocess
import cv2
import numpy as np
import pytesseract

from config import settings

DESIRED_LANGS = settings.tesseract_langs

ESSENTIAL_ELEMENTS = {
    "government of india": ["government of india", "govt of india", "government india"],
    "uidai":               ["uidai", "unique identification authority"],
    "aadhaar":             ["aadhaar", "aadhar"],
    "india":               ["india"],
}

# ── Verhoeff Algorithm (UIDAI checksum for Aadhaar) ───────────────────────────
_D = [
    [0,1,2,3,4,5,6,7,8,9],
    [1,2,3,4,0,6,7,8,9,5],
    [2,3,4,0,1,7,8,9,5,6],
    [3,4,0,1,2,8,9,5,6,7],
    [4,0,1,2,3,9,5,6,7,8],
    [5,9,8,7,6,0,4,3,2,1],
    [6,5,9,8,7,1,0,4,3,2],
    [7,6,5,9,8,2,1,0,4,3],
    [8,7,6,5,9,3,2,1,0,4],
    [9,8,7,6,5,4,3,2,1,0],
]
_P = [
    [0,1,2,3,4,5,6,7,8,9],
    [1,5,7,6,2,8,3,0,9,4],
    [5,8,0,3,7,9,6,1,4,2],
    [8,9,1,6,0,4,3,5,2,7],
    [9,4,5,3,1,2,6,8,7,0],
    [4,2,8,6,5,7,3,9,0,1],
    [2,7,9,3,8,0,6,4,1,5],
    [7,0,4,6,9,1,3,2,5,8],
]


def verhoeff_validate(number: str) -> bool:
    """Validate Aadhaar number using Verhoeff checksum (UIDAI standard)."""
    try:
        digits = [int(d) for d in reversed(number)]
        c = 0
        for i, d in enumerate(digits):
            c = _D[c][_P[i % 8][d]]
        return c == 0
    except Exception:
        return False


def _get_installed_langs(timeout_seconds: int) -> list:
    try:
        result = subprocess.run(
            ["tesseract", "--list-langs"],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
        lines = result.stdout.strip().splitlines() + result.stderr.strip().splitlines()
        return [l.strip() for l in lines if l.strip() and not l.startswith("List")]
    except Exception:
        return ["eng"]


class AadhaarOCRProcessor:
    def __init__(self, desired_langs: list[str] | None = None, list_timeout_seconds: int | None = None):
        desired_langs = desired_langs or DESIRED_LANGS
        list_timeout_seconds = list_timeout_seconds or settings.tesseract_list_timeout_seconds
        installed = _get_installed_langs(list_timeout_seconds)
        self.available_langs = [l for l in desired_langs if l in installed]
        if "eng" not in self.available_langs:
            self.available_langs.insert(0, "eng")
        self.lang_strings = ["eng"]
        if len(self.available_langs) > 1:
            self.lang_strings.append("+".join(self.available_langs))
        print(f"[OCR] Available Tesseract languages: {self.available_langs}")

    def _preprocess(self, img):
        h, w = img.shape[:2]
        if w < 1200:
            img = cv2.resize(img, None, fx=1200/w, fy=1200/w, interpolation=cv2.INTER_CUBIC)
        gray       = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        otsu       = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        gauss      = cv2.GaussianBlur(gray, (3,3), 0)
        median     = cv2.medianBlur(gray, 3)
        bilateral  = cv2.bilateralFilter(gray, 9, 75, 75)
        kernel     = np.array([[0,-1,0],[-1,5,-1],[0,-1,0]])
        sharpened  = cv2.filter2D(gray, -1, kernel)
        return [gray, otsu, gauss, median, bilateral, sharpened]

    def extract_text(self, image_path: str):
        img = cv2.imread(image_path)
        if img is None:
            return "", ""
        variants    = self._preprocess(img)
        psm_configs = ["--oem 3 --psm 6", "--oem 3 --psm 4", "--oem 3 --psm 3"]
        best_eng = best_bili = ""
        for variant in variants:
            for cfg in psm_configs:
                for lang_str in self.lang_strings:
                    try:
                        text = pytesseract.image_to_string(variant, config=cfg, lang=lang_str)
                        if lang_str == "eng":
                            if len(text.strip()) > len(best_eng.strip()):
                                best_eng = text
                        else:
                            if len(text.strip()) > len(best_bili.strip()):
                                best_bili = text
                    except Exception:
                        pass
        return best_eng, best_bili

    def extract_structured_fields(self, eng_text: str, bilingual_text: str) -> dict:
        combined = eng_text + "\n" + bilingual_text
        fields   = {}

        # Name
        nm = re.search(r'(?:name\s*[:\-]?\s*)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})', eng_text)
        if nm:
            skip  = {"Government","India","Aadhaar","Unique","Male","Female","Download","Issue","Date","Birth"}
            words = [w for w in nm.group(1).strip().split() if w not in skip]
            if len(words) >= 2:
                fields["name"] = " ".join(words)

        # DOB
        dob = re.search(
            r'(?:DOB|D\.O\.B|Date of Birth|जन्म\s*तारीख|জন্ম\s*তারিখ)[^\d]*(\d{2}[\/\-\.]\d{2}[\/\-\.]\d{4})',
            combined, re.IGNORECASE)
        if not dob:
            dob = re.search(r'\b(\d{2}[\/\-]\d{2}[\/\-]\d{4})\b', combined)
        if dob:
            fields["dob"] = dob.group(1)

        # Gender
        g = re.search(r'\b(MALE|FEMALE|TRANSGENDER|पुरुष|महिला|ਮਰਦ|ਔਰਤ)\b', combined, re.IGNORECASE)
        if g:
            raw = g.group(1).upper()
            fields["gender"] = "MALE" if raw in {"पुरुष","ਮਰਦ"} else "FEMALE" if raw in {"महिला","ਔਰਤ"} else raw

        # Aadhaar number
        valid, number = self.validate_aadhaar_number(combined)
        if valid:
            fields["aadhaar_number"] = number

        # VID
        vid = re.search(r'VID\s*[:\-]?\s*([\d\s]{19,23})', combined)
        if vid:
            fields["vid"] = re.sub(r'\s+', '', vid.group(1))

        # Address
        addr = re.search(r'(?:Address|पता|ঠিকানা)[:\-]?\s*(.{10,80})', combined, re.IGNORECASE)
        if addr:
            fields["address_snippet"] = addr.group(1).strip()

        return fields

    def validate_aadhaar_number(self, text: str):
        patterns = [
            r'\b\d{4}\s\d{4}\s\d{4}\b',
            r'\b\d{4}-\d{4}-\d{4}\b',
            r'\b\d{12}\b',
            r'\b\d{4}\s?\d{4}\s?\d{4}\b',
        ]
        for pat in patterns:
            for m in re.findall(pat, text):
                clean = re.sub(r'\D', '', m)
                if len(clean) == 12 and not clean.startswith('0'):
                    return True, clean
        return False, None

    def detect_essential_elements(self, text: str) -> list:
        detected, lower = [], text.lower()
        for el, variants in ESSENTIAL_ELEMENTS.items():
            if any(v in lower for v in variants):
                detected.append(el)
        return detected

    def process_document(self, image_path: str) -> dict:
        eng_text, bilingual_text = self.extract_text(image_path)
        combined   = eng_text + "\n" + bilingual_text
        structured = self.extract_structured_fields(eng_text, bilingual_text)
        valid, number = self.validate_aadhaar_number(combined)
        if valid and "aadhaar_number" not in structured:
            structured["aadhaar_number"] = number
        return {
            "raw_text_eng":                eng_text,
            "raw_text_bilingual":          bilingual_text,
            "structured_fields":           structured,
            "aadhaar_number":              structured.get("aadhaar_number"),
            "aadhaar_valid":               bool(valid),
            "essential_elements_detected": self.detect_essential_elements(combined),
            "has_government_text":         bool(any(v in combined.lower() for v in ["government of india","govt of india"])),
            "has_uidai_text":              bool("uidai" in combined.lower()),
            "text_length":                 int(len(combined)),
        }
