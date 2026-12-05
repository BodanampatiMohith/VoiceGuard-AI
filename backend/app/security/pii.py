import re

# PII detection patterns
PII_PATTERNS = [
    (re.compile(r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b'), "[CARD_NUMBER_REDACTED]"),
    (re.compile(r'\b\d{3}-\d{2}-\d{4}\b'), "[SSN_REDACTED]"),
    (re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'), "[EMAIL_REDACTED]"),
    (re.compile(r'\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'), "[PHONE_REDACTED]"),
    (re.compile(r'\b(?:password|passwd|pwd)\s*[:=]\s*\S+', re.IGNORECASE), "[PASSWORD_REDACTED]"),
    (re.compile(r'\b(?:account(?:\s+number)?|acct)\s*[:=#]?\s*\d{6,}\b', re.IGNORECASE), "[ACCOUNT_NUMBER_REDACTED]"),
    (re.compile(r'\b\d{5}(?:-\d{4})?\b'), "[ZIP_REDACTED]"),
    (re.compile(r'\b(?:dob|date of birth|born on)\s*[:=]?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', re.IGNORECASE), "[DOB_REDACTED]"),
    (re.compile(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b'), "[DATE_REDACTED]"),
]


def detect_pii(text: str) -> bool:
    for pattern, _ in PII_PATTERNS:
        if pattern.search(text):
            return True
    return False


def redact_pii(text: str) -> str:
    result = text
    for pattern, replacement in PII_PATTERNS:
        result = pattern.sub(replacement, result)
    return result
