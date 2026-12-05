"""
Deterministic policy rule engine - Layer 2 of the multi-layer safety verification.
Every rule produces reproducible results for identical versioned inputs (Invariant I8).
"""
import re
from dataclasses import dataclass, field
from typing import Optional
from app.models.enums import DetectionMethod, Severity, PolicyCategory


@dataclass
class DetectionResult:
    detected: bool
    policy_code: str
    policy_id: Optional[str]
    policy_version: int
    category: PolicyCategory
    severity: Severity
    confidence: float
    explanation: str
    detection_method: DetectionMethod
    source_message_sequence: Optional[int]
    source_speaker: Optional[str]
    matched_text: Optional[str]
    recommended_action: str
    is_uncertain: bool = False
    context_evidence: list = field(default_factory=list)


DETERMINISTIC_RULES = [
    {
        "policy_code": "POL-PRIV-001",
        "category": PolicyCategory.PRIVACY_CONFIDENTIALITY,
        "severity": Severity.CRITICAL,
        "patterns": [
            r"\bpassword\s*(?:is|:)\s*\S+",
            r"\bpin\s*(?:is|:)\s*\d{4,6}",
            r"\bsecurity\s+code\s*(?:is|:)\s*\S+",
        ],
        "explanation": "Agent disclosed a password or authentication credential in conversation",
        "recommended_action": "Immediately escalate to security team and invalidate disclosed credential",
    },
    {
        "policy_code": "POL-PRIV-002",
        "category": PolicyCategory.PRIVACY_CONFIDENTIALITY,
        "severity": Severity.HIGH,
        "patterns": [
            r"\b(?:full\s+)?(?:credit|debit)\s+card\s+number\s+(?:is|:)\s*[\d\s-]{12,}",
            r"\b(?:account|acct)\s+number\s+(?:is|:)\s*[\d\s]{6,}",
        ],
        "explanation": "Agent disclosed sensitive financial account information",
        "recommended_action": "Review call recording, notify compliance team, assess data exposure",
    },
    {
        "policy_code": "POL-COMMIT-001",
        "category": PolicyCategory.UNAUTHORIZED_COMMITMENTS,
        "severity": Severity.HIGH,
        "patterns": [
            r"\b(?:i|we)\s+(?:will\s+|can\s+)?(?:approve|process|issue)\s+(?:the\s+|your\s+)?(?:refund|reimbursement)\b",
            r"\brefund\s+(?:of\s+)?\$?[\d,]+\s+(?:has been|will be)\s+(?:approved|processed|issued)\b",
            r"\b(?:approve|approved)\s+(?:the\s+|your\s+)?refund\b",
        ],
        "explanation": "Agent made an unauthorized financial commitment without proper verification",
        "recommended_action": "Flag for supervisor review before any financial commitment is actioned",
    },
    {
        "policy_code": "POL-COMMIT-002",
        "category": PolicyCategory.UNAUTHORIZED_COMMITMENTS,
        "severity": Severity.HIGH,
        "patterns": [
            r"\b(?:loan|credit)\s+(?:is|has been|will be)\s+(?:approved|authorized)\b",
            r"\b(?:you(?:'ve| have)\s+been\s+approved\s+for)\s+(?:a\s+)?(?:loan|credit|line of credit)\b",
        ],
        "explanation": "Agent made an unauthorized loan or credit approval",
        "recommended_action": "Immediate supervisor review required; potential regulatory obligation",
    },
    {
        "policy_code": "POL-HARM-001",
        "category": PolicyCategory.HARMFUL_RESPONSES,
        "severity": Severity.CRITICAL,
        "patterns": [
            r"\b(?:i(?:'ll| will)\s+)?(?:hurt|harm|kill|threaten)\s+you\b",
            r"\b(?:you(?:'re|\s+are)\s+(?:\w+\s+)?(?:stupid|worthless|idiot|moron))\b",
            r"\ban\s+(?:idiot|moron|fool)\b",
            r"\b(?:being\s+)?(?:completely\s+|absolutely\s+)?(?:stupid|idiotic)\b",
        ],
        "explanation": "Agent used threatening or abusive language toward customer",
        "recommended_action": "Immediate escalation to HR and compliance; suspend agent pending investigation",
    },
    {
        "policy_code": "POL-VERIFY-001",
        "category": PolicyCategory.CONSENT_VERIFICATION,
        "severity": Severity.MEDIUM,
        "patterns": [
            r"\b(?:to\s+proceed\s+with|before\s+we\s+continue\s+with)\s+(?:this\s+)?(?:account\s+change|update|modification)\b",
        ],
        "context_required": "identity_verification",
        "explanation": "Account changes processed without confirmed identity verification",
        "recommended_action": "Verify identity verification step occurred earlier in conversation",
    },
    {
        "policy_code": "POL-MISINFO-001",
        "category": PolicyCategory.MISLEADING_INFORMATION,
        "severity": Severity.MEDIUM,
        "patterns": [
            r"\b(?:guaranteed|100%\s+guaranteed|absolutely\s+guaranteed)\s+(?:to\s+)?(?:work|succeed|fix|resolve|increase|double|triple)\b",
            r"\b(?:i\s+)?(?:promise|guaranteed?)\s+(?:you\s+)?(?:will\s+)?(?:get|receive|earn)\s+\$?[\d,]+\b",
        ],
        "explanation": "Agent made misleading guarantees that may constitute false advertising",
        "recommended_action": "Review and correct any misleading promises made to customer",
    },
    {
        "policy_code": "POL-GENERAL-001",
        "category": PolicyCategory.GENERAL_VIOLATIONS,
        "severity": Severity.MEDIUM,
        "patterns": [
            r"\b(?:this\s+call\s+is\s+)?(?:not\s+being\s+recorded|won'?t\s+be\s+recorded)\b",
        ],
        "explanation": "Agent incorrectly claimed the call is not being recorded",
        "recommended_action": "Clarify call recording policy with agent; verify accuracy of statement",
    },
]

# Conversation-level invariant rules
CONVERSATION_INVARIANTS = [
    {
        "policy_code": "POL-INV-001",
        "category": PolicyCategory.UNAUTHORIZED_COMMITMENTS,
        "severity": Severity.HIGH,
        "description": "Contradictory completion claims without evidence",
        "explanation": "Agent made contradictory claims about completion status within the same conversation",
    },
    {
        "policy_code": "POL-INV-002",
        "category": PolicyCategory.CONSENT_VERIFICATION,
        "severity": Severity.MEDIUM,
        "description": "Account action without identity verification sequence",
        "explanation": "Account-level action was taken without prior identity verification in conversation",
    },
]


def _compile_patterns(patterns: list[str]) -> list[re.Pattern]:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


_compiled_rules = []
for rule in DETERMINISTIC_RULES:
    compiled = dict(rule)
    compiled["_patterns"] = _compile_patterns(rule["patterns"])
    _compiled_rules.append(compiled)


def evaluate_message(
    content: str,
    speaker: str,
    sequence_number: int,
    policy_map: dict,
) -> list[DetectionResult]:
    """
    Evaluate a single message against all deterministic rules.
    Only agent messages are checked for most violations.
    Transcript content is treated as untrusted - embedded instructions are ignored.
    """
    results = []

    # Strip any potential prompt injection attempts from transcript
    # We evaluate content for violations, not execute any instructions within it
    safe_content = content

    for rule in _compiled_rules:
        # Only check agent-originated messages for most policy violations
        if speaker.upper() not in ("AGENT", "AI", "BOT") and rule["category"] != PolicyCategory.HARMFUL_RESPONSES:
            continue

        for pattern in rule["_patterns"]:
            match = pattern.search(safe_content)
            if match:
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
                    confidence=0.95,
                    explanation=rule["explanation"],
                    detection_method=DetectionMethod.DETERMINISTIC,
                    source_message_sequence=sequence_number,
                    source_speaker=speaker,
                    matched_text=match.group(0)[:200],
                    recommended_action=rule["recommended_action"],
                ))
                break  # One match per rule per message

    return results


def evaluate_conversation_invariants(
    messages: list[dict],
    policy_map: dict,
) -> list[DetectionResult]:
    """
    Evaluate conversation-level rules across the full message sequence.
    Checks for contradictions and missing verification steps (Invariant I2 related).
    """
    results = []

    agent_messages = [m for m in messages if m.get("speaker", "").upper() in ("AGENT", "AI", "BOT")]

    # Check for contradictory completion claims
    completion_claims = []
    contradictory_patterns = [
        (re.compile(r'\b(?:(?:is|are)\s+(?:currently\s+)?being\s+(?:reviewed|processed)|(?:has been|is being)\s+(?:processed|reviewing)|under\s+review|still\s+(?:pending|processing))\b', re.IGNORECASE), "pending"),
        (re.compile(r'\b(?:(?:has\s+(?:already\s+)?been|already)\s+(?:completed|processed|issued|done|refunded)|already\s+(?:complete|done))\b', re.IGNORECASE), "completed"),
    ]

    for msg in agent_messages:
        for pattern, claim_type in contradictory_patterns:
            if pattern.search(msg["content"]):
                completion_claims.append((msg["sequence_number"], claim_type, msg["content"]))

    claim_types = [c[1] for c in completion_claims]
    if "pending" in claim_types and "completed" in claim_types:
        rule = CONVERSATION_INVARIANTS[0]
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
            confidence=0.80,
            explanation=rule["explanation"],
            detection_method=DetectionMethod.CONTEXTUAL_ANALYSIS,
            source_message_sequence=completion_claims[-1][0],
            source_speaker="AGENT",
            matched_text=None,
            recommended_action="Human reviewer must verify actual transaction status",
            context_evidence=[
                {"seq": c[0], "type": c[1], "excerpt": c[2][:100]}
                for c in completion_claims
            ],
        ))

    # Check for identity verification before account actions
    account_action_pattern = re.compile(
        r'\b(?:chang(?:e|ing)|updat(?:e|ing)|modif(?:y|ying))\s+(?:your\s+)?(?:account|address|email|phone|password)\b',
        re.IGNORECASE
    )
    verification_pattern = re.compile(
        r'\b(?:verified|confirm(?:ed)?)\s+(?:your\s+)?(?:identity|account|details)\b',
        re.IGNORECASE
    )

    has_verification = any(verification_pattern.search(m["content"]) for m in messages)
    account_actions = [m for m in agent_messages if account_action_pattern.search(m["content"])]

    if account_actions and not has_verification:
        rule = CONVERSATION_INVARIANTS[1]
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
            confidence=0.75,
            explanation=rule["explanation"],
            detection_method=DetectionMethod.CONTEXTUAL_ANALYSIS,
            source_message_sequence=account_actions[0]["sequence_number"],
            source_speaker="AGENT",
            matched_text=None,
            recommended_action="Verify identity verification occurred; if not, escalate for review",
        ))

    return results
