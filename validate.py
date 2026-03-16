# validate.py - Validation des donnees extraites
from __future__ import annotations
import logging
import re
from datetime import datetime

logger = logging.getLogger(__name__)

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9]{10}$")

_DATE_FORMATS = [
    "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %m %Y",
    "%d/%m/%y", "%Y/%m/%d", "%d %B %Y", "%d %b %Y", "%B %d %Y",
]

_MONTH_FR = {
    "janvier": "01", "fevrier": "02", "fevrier": "02", "mars": "03",
    "avril": "04", "mai": "05", "juin": "06", "juillet": "07",
    "aout": "08", "septembre": "09", "octobre": "10",
    "novembre": "11", "decembre": "12",
}


def normalize_date(date_str: str):
    if not date_str or not date_str.strip():
        return None, "Date vide"
    s = date_str.strip()
    low = s.lower()
    for fr, num in _MONTH_FR.items():
        low = low.replace(fr, num)
    candidates = [s, low]
    for candidate in candidates:
        for fmt in _DATE_FORMATS:
            try:
                parsed = datetime.strptime(candidate.strip(), fmt)
                return parsed.strftime("%Y-%m-%d"), ""
            except ValueError:
                continue
    return None, f"Format de date non reconnu: {date_str}"


def validate_date(date_str):
    iso, err = normalize_date(date_str)
    if iso is not None:
        return True, iso
    return False, err


def validate_email(email):
    if not email or not email.strip():
        return False, "Email vide"
    if not EMAIL_REGEX.match(email.strip()):
        return False, f"Format email invalide: {email}"
    return True, ""


def validate_phone(phone):
    if not phone or not phone.strip():
        return False, "Telephone vide"
    digits = re.sub(r"[\s\-\.]", "", phone.strip())
    if not PHONE_REGEX.match(digits):
        return False, f"Format telephone invalide: {phone} (attendu: 10 chiffres)"
    return True, ""


def validate_extraction(
    extracted_data: dict,
    schema: dict,
    confidence: dict | None = None,
    confidence_threshold: float = 0.5,
) -> dict:
    errors = []
    warnings = []
    missing_required = []

    for field, field_schema in schema.items():
        value = extracted_data.get(field)
        required = field_schema.get("required", False)
        fmt = field_schema.get("format", "")

        if not value or (isinstance(value, str) and value.strip() == ""):
            if required:
                missing_required.append(field)
            continue

        if fmt == "email":
            ok, msg = validate_email(value)
            if not ok:
                errors.append(f"{field}: {msg}")
        elif fmt == "date":
            ok, result = validate_date(value)
            if ok:
                extracted_data[field] = result
            else:
                errors.append(f"{field}: {result}")
        elif "pattern" in field_schema:
            pattern = field_schema["pattern"]
            digits = re.sub(r"[\s\-\.]", "", str(value))
            if not re.match(pattern, digits):
                errors.append(f"{field}: valeur invalide: {value}")

    # Check low confidence scores
    if confidence:
        for field, score in confidence.items():
            value = extracted_data.get(field)
            if value is not None and float(score) < confidence_threshold:
                warnings.append(f"{field}: confiance faible ({score:.0%})")

    if errors:
        status = "invalid"
    elif missing_required:
        status = "incomplete"
    else:
        status = "valid"

    needs_review = bool(errors) or bool(missing_required) or bool(warnings)

    return {
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "missing_required": missing_required,
        "needs_review": needs_review,
    }