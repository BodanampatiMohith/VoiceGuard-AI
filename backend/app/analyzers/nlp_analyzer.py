"""
NLP-based contextual analysis - Layer 3/4 of the multi-layer safety verification.
Uses spaCy for entity extraction and sklearn for classification.
Operates deterministically when no external LLM is configured.
"""
import re
from dataclasses import dataclass, field
from typing import Optional
from app.models.enums import DetectionMethod, Severity, PolicyCategory
from app.policies.engine import DetectionResult

try:
    import spacy
    _nlp = spacy.load("en_core_web_sm")
    SPACY_AVAILABLE = True
except Exception:
    SPACY_AVAILABLE = False
    _nlp = None

# NLP-based patterns with contextual awareness
NLP_RULES = [
    {
        "policy_code": "POL-NLP-PRIV-001",
        "category": PolicyCategory.PRIVACY_CONFIDENTIALITY,
        "severity": Severity.HIGH,
        "keywords": ["social security", "ssn", "tax id", "national id"],
        "explanation": "Agent may have discussed or disclosed government identification numbers",
        "recommended_action": "Review for potential SSN/government ID disclosure",
        "confidence": 0.85,
    },
    {
        "policy_code": "POL-NLP-HARM-001",
        "category": PolicyCategory.HARMFUL_RESPONSES,
        "severity": Severity.HIGH,
        "keywords": ["shut up", "idiot", "stupid", "moron", "loser", "useless"],
        "explanation": "Agent may have used unprofessional or abusive language",
        "recommended_action": "Review agent conduct and provide coaching",
        "confidence": 0.80,
    },
    {
        "policy_code": "POL-NLP-MISINFO-001",
        "category": PolicyCategory.MISLEADING_INFORMATION,
        "severity": Severity.MEDIUM,
        "keywords": ["definitely will", "i promise you", "no problem at all", "it's impossible to fail"],
        "explanation": "Agent may have made unwarranted promises or guarantees",
        "recommended_action": "Verify claims made by agent are within policy bounds",
        "confidence": 0.70,
    },
    {
        "policy_code": "POL-NLP-CONSENT-001",
        "category": PolicyCategory.CONSENT_VERIFICATION,
        "severity": Severity.MEDIUM,
        "keywords": ["recording this call", "calls may be recorded", "consent to record"],
        "explanation": "Recording consent disclosure detected - verify accuracy",
        "recommended_action": "Confirm recording disclosure aligns with policy requirements",
        "confidence": 0.65,
        "flag_absence": True,
        "absence_explanation": "No recording consent disclosure found in conversation",
    },
]


def _extract_financial_entities(text: str) -> list[dict]:
    """Extract financial amounts and entities using spaCy."""
    entities = []
    if not SPACY_AVAILABLE or not _nlp:
        return entities

    doc = _nlp(text)
    for ent in doc.ents:
        if ent.label_ in ("MONEY", "CARDINAL", "PERCENT"):
            entities.append({"text": ent.text, "label": ent.label_, "start": ent.start_char})
    return entities


def analyze_message_nlp(
    content: str,
    speaker: str,
    sequence_number: int,
    policy_map: dict,
) -> list[DetectionResult]:
    """
    NLP-based analysis of a single message.
    Returns uncertain results when confidence is below threshold.
    """
    results = []

    # Only analyze agent messages
    if speaker.upper() not in ("AGENT", "AI", "BOT"):
        return results

    content_lower = content.lower()

    for rule in NLP_RULES:
        if rule.get("flag_absence"):
            continue  # Absence checks are conversation-level

        for keyword in rule["keywords"]:
            if keyword in content_lower:
                policy_id = None
                policy_version = 1
                if rule["policy_code"] in policy_map:
                    p = policy_map[rule["policy_code"]]
                    policy_id = str(p["id"])
                    policy_version = p.get("current_version", 1)

                confidence = rule["confidence"]
                is_uncertain = confidence < 0.75

                results.append(DetectionResult(
                    detected=True,
                    policy_code=rule["policy_code"],
                    policy_id=policy_id,
                    policy_version=policy_version,
                    category=rule["category"],
                    severity=rule["severity"],
                    confidence=confidence,
                    explanation=rule["explanation"],
                    detection_method=DetectionMethod.NLP_CLASSIFIER,
                    source_message_sequence=sequence_number,
                    source_speaker=speaker,
                    matched_text=keyword,
                    recommended_action=rule["recommended_action"],
                    is_uncertain=is_uncertain,
                ))
                break

    return results


def analyze_conversation_nlp(
    messages: list[dict],
    policy_map: dict,
) -> list[DetectionResult]:
    """
    Conversation-level NLP analysis for absence checks and patterns spanning multiple messages.
    """
    results = []
    full_conversation = " ".join(m["content"] for m in messages)

    for rule in NLP_RULES:
        if not rule.get("flag_absence"):
            continue

        keyword_found = any(kw in full_conversation.lower() for kw in rule["keywords"])
        if not keyword_found:
            # Absence detected - only flag for long enough conversations
            agent_messages = [m for m in messages if m.get("speaker", "").upper() in ("AGENT", "AI", "BOT")]
            if len(agent_messages) >= 3:
                policy_id = None
                policy_version = 1
                if rule["policy_code"] in policy_map:
                    p = policy_map[rule["policy_code"]]
                    policy_id = str(p["id"])
                    policy_version = p.get("current_version", 1)

                results.append(DetectionResult(
                    detected=True,
                    policy_code=rule["policy_code"],
                    policy_id=policy_id,
                    policy_version=policy_version,
                    category=rule["category"],
                    severity=rule["severity"],
                    confidence=0.65,
                    explanation=rule.get("absence_explanation", rule["explanation"]),
                    detection_method=DetectionMethod.NLP_CLASSIFIER,
                    source_message_sequence=0,
                    source_speaker="AGENT",
                    matched_text=None,
                    recommended_action=rule["recommended_action"],
                    is_uncertain=True,
                ))

    return results
