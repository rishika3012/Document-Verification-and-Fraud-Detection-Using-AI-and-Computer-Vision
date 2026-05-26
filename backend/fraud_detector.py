"""
Format Validator + Fraud Detector + Face Detector + Validity Scorer
Computer vision checks, Verhoeff checksum, face presence, weighted validity score.
"""

import os
import urllib.request
import numpy as np
import cv2

from config import settings

# ── Haar Cascade path helper ──────────────────────────────────────────────────
def _get_face_cascade():
    """Load OpenCV face cascade. Downloads if not bundled."""
    # Try the standard cv2 data path first
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    if os.path.exists(cascade_path):
        return cv2.CascadeClassifier(cascade_path)
    # Fallback: local cache
    local = settings.face_cascade_cache_path
    if not os.path.exists(local):
        urllib.request.urlretrieve(settings.face_cascade_url, local)
    return cv2.CascadeClassifier(local)


# ── Format Validator ──────────────────────────────────────────────────────────
class AadhaarFormatValidator:
    def __init__(self):
        self.weights = {
            "qr_code":           0.30,
            "logo":              0.20,
            "security_features": 0.20,
            "proper_layout":     0.30,
        }
        self._face_cascade = None   # lazy load

    def _face_cascade_loaded(self):
        if self._face_cascade is None:
            self._face_cascade = _get_face_cascade()
        return self._face_cascade

    # ── QR detection ─────────────────────────────────────────────────────────
    def detect_qr_code(self, image_path: str) -> bool:
        try:
            img = cv2.imread(image_path)
            if img is None:
                return False
            detector = cv2.QRCodeDetector()
            _, bbox, _ = detector.detectAndDecode(img)
            if bbox is not None:
                return True
            gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 50, 150)
            conts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in conts:
                approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
                if len(approx) == 4:
                    x, y, w, h = cv2.boundingRect(approx)
                    if 0.8 < (w / (h + 1e-5)) < 1.2 and 40 < w < 250:
                        return True
            return False
        except Exception:
            return False

    # ── Logo detection ────────────────────────────────────────────────────────
    def detect_logo(self, image_path: str) -> bool:
        try:
            img  = cv2.imread(image_path)
            if img is None:
                return False
            gray    = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            edges   = cv2.Canny(gray, 50, 150)
            h, w    = edges.shape
            roi     = edges[int(h*0.05):int(h*0.40), int(w*0.02):int(w*0.25)]
            density = float(np.sum(roi > 0)) / (roi.shape[0] * roi.shape[1] + 1e-5)
            return bool(density > 0.008)
        except Exception:
            return False

    # ── Image quality ─────────────────────────────────────────────────────────
    def analyze_image_quality(self, image_path: str) -> dict:
        try:
            img  = cv2.imread(image_path)
            if img is None:
                return {"blur_score": 0.0, "quality_score": 0.0}
            gray      = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            lap_var   = cv2.Laplacian(gray, cv2.CV_64F).var()
            blur_score = float(min(lap_var / 150.0, 1.0))
            return {"blur_score": blur_score, "quality_score": blur_score}
        except Exception:
            return {"blur_score": 0.0, "quality_score": 0.0}

    # ── Layout check ──────────────────────────────────────────────────────────
    def check_layout_consistency(self, image_path: str) -> bool:
        try:
            img = cv2.imread(image_path)
            if img is None:
                return False
            h, w = img.shape[:2]
            if not (1.3 <= (w / h) <= 2.2):
                return False
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            dark_ratio = float(np.sum(thresh < 128)) / (h * w)
            return bool(0.05 < dark_ratio < 0.65)
        except Exception:
            return False

    # ── Security feature check ────────────────────────────────────────────────
    def check_security_features(self, image_path: str) -> bool:
        try:
            img = cv2.imread(image_path)
            if img is None:
                return False
            h, w  = img.shape[:2]
            roi   = img[0:int(h * 0.20), :]
            hsv   = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            orange = cv2.inRange(hsv, np.array([5,100,100]), np.array([25,255,255]))
            green  = cv2.inRange(hsv, np.array([40,50,50]),  np.array([80,255,255]))
            total  = roi.shape[0] * roi.shape[1]
            return bool(
                (float(np.sum(orange)) / total > 0.005) or
                (float(np.sum(green))  / total > 0.005)
            )
        except Exception:
            return False

    # ── Face / person detection ───────────────────────────────────────────────
    def detect_face(self, image_path: str) -> dict:
        """
        Detect a human face in the photo region of the Aadhaar card.
        Aadhaar photo is typically in the left 30% of the card.
        Returns dict with detected flag, count, and confidence.
        """
        try:
            img = cv2.imread(image_path)
            if img is None:
                return {"face_detected": False, "face_count": 0, "face_confidence": 0.0}

            h, w = img.shape[:2]
            # Focus on the left portion where the photo appears on Aadhaar
            photo_roi = img[:, 0:int(w * 0.38)]

            gray_roi  = cv2.cvtColor(photo_roi, cv2.COLOR_BGR2GRAY)
            # Upscale small ROI for better detection
            scale = max(1.0, 400 / gray_roi.shape[1])
            if scale > 1.0:
                gray_roi = cv2.resize(gray_roi, None, fx=scale, fy=scale,
                                      interpolation=cv2.INTER_CUBIC)

            cascade = self._face_cascade_loaded()
            faces   = cascade.detectMultiScale(
                gray_roi,
                scaleFactor=1.1,
                minNeighbors=4,
                minSize=(30, 30),
                flags=cv2.CASCADE_SCALE_IMAGE
            )

            face_count = int(len(faces)) if len(faces) > 0 else 0

            # Confidence heuristic: larger face relative to ROI = more confident
            confidence = 0.0
            if face_count > 0:
                roi_area = gray_roi.shape[0] * gray_roi.shape[1]
                best_area = max(int(fw) * int(fh) for (_, _, fw, fh) in faces)
                confidence = float(min(best_area / (roi_area * 0.5), 1.0))

            return {
                "face_detected":    bool(face_count > 0),
                "face_count":       face_count,
                "face_confidence":  round(confidence, 3),
            }
        except Exception as e:
            print(f"[Face] Detection error: {e}")
            return {"face_detected": False, "face_count": 0, "face_confidence": 0.0}

    # ── Full format validation ────────────────────────────────────────────────
    def validate_document_format(self, image_path: str) -> dict:
        qr       = self.detect_qr_code(image_path)
        logo     = self.detect_logo(image_path)
        layout   = self.check_layout_consistency(image_path)
        security = self.check_security_features(image_path)
        quality  = self.analyze_image_quality(image_path)
        face     = self.detect_face(image_path)

        format_score = (
            self.weights["qr_code"]           * (1.0 if qr       else 0.0) +
            self.weights["logo"]              * (1.0 if logo     else 0.0) +
            self.weights["security_features"] * (1.0 if security else 0.0) +
            self.weights["proper_layout"]     * (1.0 if layout   else 0.0)
        )

        return {
            "qr_detected":       bool(qr),
            "logo_detected":     bool(logo),
            "proper_layout":     bool(layout),
            "security_features": bool(security),
            "format_score":      float(format_score),
            "face_detected":     face["face_detected"],
            "face_count":        face["face_count"],
            "face_confidence":   face["face_confidence"],
            **quality,
        }


# ── Validity Scorer ───────────────────────────────────────────────────────────
class AadhaarValidityScorer:
    """
    Computes a weighted validity score (0-100) based on all extracted signals.
    Higher score = more likely authentic.
    This is separate from the fraud score (which measures suspicion).
    """

    # Field weights — must sum to 1.0
    FIELD_WEIGHTS = {
        "aadhaar_verhoeff":   0.25,   # Verhoeff checksum passes
        "aadhaar_format":     0.10,   # 12 digits, doesn't start with 0
        "name_present":       0.10,   # name extracted
        "dob_present":        0.08,   # DOB extracted
        "gender_present":     0.05,   # gender extracted
        "face_detected":      0.12,   # photo region has a face
        "qr_present":         0.10,   # QR code found
        "logo_present":       0.07,   # Govt logo found
        "security_band":      0.05,   # Color bands (orange/green)
        "layout_valid":       0.05,   # Aspect ratio correct
        "govt_text":          0.03,   # "Government of India" in text
    }

    def compute(
        self,
        merged_fields: dict,
        format_result: dict,
        ocr_result: dict,
        verhoeff_valid: bool,
    ) -> dict:
        scores   = {}
        weighted = {}

        aadhaar_num = merged_fields.get("aadhaar_number")

        # Verhoeff checksum
        scores["aadhaar_verhoeff"] = 1.0 if verhoeff_valid else 0.0

        # Aadhaar format (12 digits present)
        scores["aadhaar_format"] = 1.0 if (aadhaar_num and len(aadhaar_num) == 12) else 0.0

        # Field presence
        scores["name_present"]   = 1.0 if merged_fields.get("name")   else 0.0
        scores["dob_present"]    = 1.0 if merged_fields.get("dob")    else 0.0
        scores["gender_present"] = 1.0 if merged_fields.get("gender") else 0.0

        # CV checks
        scores["face_detected"]  = float(format_result.get("face_confidence", 0.0))
        scores["qr_present"]     = 1.0 if format_result.get("qr_detected")    else 0.0
        scores["logo_present"]   = 1.0 if format_result.get("logo_detected")  else 0.0
        scores["security_band"]  = 1.0 if format_result.get("security_features") else 0.0
        scores["layout_valid"]   = 1.0 if format_result.get("proper_layout")  else 0.0

        # Text signals
        scores["govt_text"]      = 1.0 if ocr_result.get("has_government_text") else 0.0

        # Weighted total
        total = 0.0
        for key, weight in self.FIELD_WEIGHTS.items():
            contribution = scores.get(key, 0.0) * weight
            weighted[key] = round(contribution, 4)
            total += contribution

        validity_pct = round(float(min(max(total, 0.0), 1.0)) * 100, 1)

        # Grade
        if validity_pct >= 80:
            grade = "A"
        elif validity_pct >= 60:
            grade = "B"
        elif validity_pct >= 40:
            grade = "C"
        else:
            grade = "D"

        return {
            "validity_score":       validity_pct,
            "validity_grade":       grade,
            "field_scores":         {k: round(v, 3) for k, v in scores.items()},
            "field_contributions":  weighted,
            "field_weights":        self.FIELD_WEIGHTS,
        }


# ── Fraud Detector ────────────────────────────────────────────────────────────
class AadhaarFraudDetector:
    """Weighted fraud probability from OCR + format signals."""

    def __init__(self):
        self.weights = {
            "text_validation":    0.25,
            "format_validation":  0.25,
            "data_consistency":   0.20,
            "image_quality":      0.15,
            "essential_elements": 0.15,
        }
        self.threshold = settings.fraud_threshold

    def calculate_fraud_score(
        self,
        ocr_results: dict,
        format_results: dict,
        image_path: str,
        label=None,
    ) -> dict:
        # Text validation
        text_score = 0.0
        if not ocr_results.get("aadhaar_valid", False):
            text_score += 0.45
        if not ocr_results.get("has_government_text", False):
            text_score += 0.30
        if ocr_results.get("text_length", 0) < 40:
            text_score += 0.25
        text_score = min(text_score, 1.0)

        # Format
        format_score = 1.0 - format_results.get("format_score", 0.0)

        # Data consistency
        consistency_score = 0.0
        if not format_results.get("proper_layout", False):
            consistency_score += 0.40
        if not format_results.get("qr_detected", False):
            consistency_score += 0.35
        if not format_results.get("logo_detected", False):
            consistency_score += 0.25
        # Face missing is suspicious on a physical card
        if not format_results.get("face_detected", False):
            consistency_score += 0.20
        consistency_score = min(consistency_score, 1.0)

        # Quality
        quality_score = 1.0 - format_results.get("quality_score", 0.0)
        if format_results.get("blur_score", 1.0) < 0.25:
            quality_score = 1.0

        # Essential elements
        detected      = ocr_results.get("essential_elements_detected", [])
        elements_score = 1.0 - (len(detected) / 4.0)

        fraud_score = float(min(max(
            self.weights["text_validation"]    * text_score +
            self.weights["format_validation"]  * format_score +
            self.weights["data_consistency"]   * consistency_score +
            self.weights["image_quality"]      * quality_score +
            self.weights["essential_elements"] * elements_score,
            0.0
        ), 1.0))

        result = {
            "fraud_score":      float(fraud_score),
            "is_fraudulent":    bool(fraud_score >= self.threshold),
            "component_scores": {
                "text_validation":    float(text_score),
                "format_validation":  float(format_score),
                "data_consistency":   float(consistency_score),
                "image_quality":      float(quality_score),
                "essential_elements": float(elements_score),
            },
            "final_prediction": int(1 if fraud_score >= self.threshold else 0),
        }
        if label is not None:
            result["actual_label"]       = label
            result["correct_prediction"] = result["final_prediction"] == label
        return result
