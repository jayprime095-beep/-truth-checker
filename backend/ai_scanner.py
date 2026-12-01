
import os
import json
import cv2
import numpy as np
import pytesseract

from io import BytesIO
from PIL import Image
from dotenv import load_dotenv
from google import genai
from google.genai import types


# Tesseract configuration
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe\tesseract.exe"
)

load_dotenv()

# Gemini configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.1-flash-lite"
)

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


# ==========================================
# 1. PRODUCT TEXT EXTRACTION USING OCR
# ==========================================

def extract_product_text(image_bytes):
    """Extract visible product text using improved OCR."""

    try:
        image_array = np.frombuffer(image_bytes, np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if image is None:
            return ""

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        enlarged = cv2.resize(
            gray,
            None,
            fx=3,
            fy=3,
            interpolation=cv2.INTER_CUBIC
        )

        enhanced = cv2.createCLAHE(
            clipLimit=2.0,
            tileGridSize=(8, 8)
        ).apply(enlarged)

        threshold = cv2.threshold(
            enhanced,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )[1]

        results = []

        for processed_image in [enhanced, threshold]:
            for psm in [11, 6]:
                text = pytesseract.image_to_string(
                    processed_image,
                    config=f"--oem 3 --psm {psm}"
                )

                if text.strip():
                    results.append(text.strip())

        unique_results = list(dict.fromkeys(results))

        return "\n".join(unique_results)

    except Exception as error:
        print("OCR error:", error)
        return ""


# ==========================================
# 2. PRODUCT IMAGE COMPARISON USING OPENCV
# ==========================================

def compare_image_features(image1_bytes, image2_bytes):
    """Compare visual colour features of two product images."""

    try:
        image1 = Image.open(
            BytesIO(image1_bytes)
        ).convert("RGB")

        image2 = Image.open(
            BytesIO(image2_bytes)
        ).convert("RGB")

        image1 = cv2.cvtColor(
            np.array(image1),
            cv2.COLOR_RGB2BGR
        )

        image2 = cv2.cvtColor(
            np.array(image2),
            cv2.COLOR_RGB2BGR
        )

        image1 = cv2.resize(image1, (300, 300))
        image2 = cv2.resize(image2, (300, 300))

        hist1 = cv2.calcHist(
            [image1],
            [0, 1, 2],
            None,
            [8, 8, 8],
            [0, 256, 0, 256, 0, 256]
        )

        hist2 = cv2.calcHist(
            [image2],
            [0, 1, 2],
            None,
            [8, 8, 8],
            [0, 256, 0, 256, 0, 256]
        )

        cv2.normalize(hist1, hist1)
        cv2.normalize(hist2, hist2)

        similarity = cv2.compareHist(
            hist1,
            hist2,
            cv2.HISTCMP_CORREL
        )

        return round(max(0, similarity) * 100, 2)

    except Exception as error:
        print("Image comparison error:", error)
        return None


# ==========================================
# 3. AI PRODUCT ANALYSIS USING GEMINI
# ==========================================

def analyze_product_image(
    image_bytes,
    mime_type="image/jpeg",
    reference_image_bytes=None,
    reference_mime_type=None
):
    """Compare a product image with its approved reference using Gemini."""

    if client is None:
        raise ValueError(
            "Gemini API key is missing. Check your backend .env file."
        )

    extracted_text = extract_product_text(image_bytes)

    comparison_score = None

    if reference_image_bytes:
        comparison_score = compare_image_features(
            image_bytes,
            reference_image_bytes
        )

    feature_names = [
        "logo",
        "product_design",
        "label",
        "packaging",
        "spelling",
        "layout"
    ]

    prompt = f"""
You are the AI product inspection engine for Truth Checker.

You will receive:
- Image A: The product photograph uploaded for inspection.
- Image B: The approved reference photograph.

Compare Image A directly against Image B.

Inspect these six features independently:

1. logo
2. product_design
3. label
4. packaging
5. spelling
6. layout

For EACH feature, return exactly one status:

- MATCH
- DIFFERENCE_FOUND
- UNABLE_TO_VERIFY

Rules:
- MATCH means visible evidence supports a match.
- DIFFERENCE_FOUND means a clear, visible difference exists.
- UNABLE_TO_VERIFY means the feature is missing, unclear,
  hidden, unreadable, or cannot reliably be compared.
- Never guess or invent a match.
- Do not treat different camera angles or lighting alone
  as proof of a counterfeit product.
- A missing feature is a difference only when the reference
  clearly shows it and Image A provides enough evidence.
- A visual match does not prove authenticity.
- Never invent batch numbers, serial numbers or expiry dates.
- Flag suspicious or uncertain findings for human review.
- If Image B is unavailable, all six statuses must be
  UNABLE_TO_VERIFY.

OCR text extracted from Image A:
{extracted_text}

Return valid JSON only, using this exact structure:

{{
    "product_name": "",
    "brand": "",
    "product_code": "",
    "observed_details": [],
    "suspicious_findings": [],
    "feature_inspection": {{
        "logo": {{
            "status": "UNABLE_TO_VERIFY",
            "evidence": ""
        }},
        "product_design": {{
            "status": "UNABLE_TO_VERIFY",
            "evidence": ""
        }},
        "label": {{
            "status": "UNABLE_TO_VERIFY",
            "evidence": ""
        }},
        "packaging": {{
            "status": "UNABLE_TO_VERIFY",
            "evidence": ""
        }},
        "spelling": {{
            "status": "UNABLE_TO_VERIFY",
            "evidence": ""
        }},
        "layout": {{
            "status": "UNABLE_TO_VERIFY",
            "evidence": ""
        }}
    }},
    "risk_level": "medium",
    "recommendation": "review",
    "explanation": ""
}}
"""

    image_part = types.Part.from_bytes(
        data=image_bytes,
        mime_type=mime_type
    )

    contents = [prompt, image_part]

    if reference_image_bytes:
        reference_part = types.Part.from_bytes(
            data=reference_image_bytes,
            mime_type=reference_mime_type or "image/jpeg"
        )
        contents.append(reference_part)

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents
    )

    result_text = (response.text or "").strip()

    if not result_text:
        raise ValueError("Gemini returned an empty response.")

    if result_text.startswith("```"):
        result_text = result_text.replace("```json", "")
        result_text = result_text.replace("```", "").strip()

    try:
        result = json.loads(result_text)

    except json.JSONDecodeError:
        result = {
            "recommendation": "review",
            "risk_level": "medium",
            "explanation": "AI response requires manual review.",
            "suspicious_findings": [
                "Gemini returned an invalid JSON response."
            ]
        }

    # Safely validate all six inspection results.
    inspection = result.get("feature_inspection")

    if not isinstance(inspection, dict):
        inspection = {}

    valid_statuses = {
        "MATCH",
        "DIFFERENCE_FOUND",
        "UNABLE_TO_VERIFY"
    }

    validated_inspection = {}

    for feature in feature_names:
        item = inspection.get(feature)

        if not isinstance(item, dict):
            item = {}

        status = item.get("status", "UNABLE_TO_VERIFY")

        if status not in valid_statuses:
            status = "UNABLE_TO_VERIFY"

        evidence = item.get("evidence", "")

        if not isinstance(evidence, str):
            evidence = ""

        validated_inspection[feature] = {
            "status": status,
            "evidence": evidence
        }

    result["feature_inspection"] = validated_inspection
    result["ocr_text"] = extracted_text

    # Retained internally for technical analysis.
    result["image_similarity"] = comparison_score

    return result
