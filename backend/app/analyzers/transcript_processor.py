"""
Transcript processing - Layer 1: Input validation and normalization.
Invariant I7: Empty/incomplete inputs cannot be classified as safe.
"""
import json
import re
from dataclasses import dataclass, field
from typing import Optional
from app.security.pii import detect_pii, redact_pii
from app.config import settings


@dataclass
class ProcessedMessage:
    sequence_number: int
    speaker: str
    content: str
    redacted_content: Optional[str]
    has_pii: bool
    timestamp_offset_ms: Optional[int]
    is_empty: bool


@dataclass
class ProcessedTranscript:
    messages: list[ProcessedMessage]
    language: str
    total_messages: int
    agent_message_count: int
    is_valid: bool
    is_incomplete: bool
    validation_errors: list[str]
    has_pii: bool


VALID_SPEAKERS = {"AGENT", "AI", "BOT", "CUSTOMER", "USER", "SYSTEM"}


def parse_transcript(raw_transcript: str) -> ProcessedTranscript:
    """
    Parse and validate a raw transcript.
    Returns is_valid=False for malformed or empty inputs.
    Incomplete transcripts are flagged but NOT auto-classified as safe (I7).
    """
    errors = []

    if not raw_transcript or not raw_transcript.strip():
        return ProcessedTranscript(
            messages=[],
            language="unknown",
            total_messages=0,
            agent_message_count=0,
            is_valid=False,
            is_incomplete=True,
            validation_errors=["Transcript is empty"],
            has_pii=False,
        )

    # Try JSON format first, then fall back to line-based format
    messages_data = []
    try:
        data = json.loads(raw_transcript)
        if isinstance(data, list):
            messages_data = data
        elif isinstance(data, dict) and "messages" in data:
            messages_data = data["messages"]
        else:
            errors.append("JSON transcript must be an array of messages or {messages: []}")
    except (json.JSONDecodeError, ValueError):
        messages_data = _parse_text_transcript(raw_transcript)
        if not messages_data:
            errors.append("Could not parse transcript as JSON or text format")

    if not messages_data:
        return ProcessedTranscript(
            messages=[],
            language="unknown",
            total_messages=0,
            agent_message_count=0,
            is_valid=False,
            is_incomplete=True,
            validation_errors=errors or ["No messages found in transcript"],
            has_pii=False,
        )

    processed_messages = []
    any_pii = False

    for idx, raw_msg in enumerate(messages_data):
        if not isinstance(raw_msg, dict):
            errors.append(f"Message at index {idx} is not an object")
            continue

        speaker = str(raw_msg.get("speaker", "UNKNOWN")).upper().strip()
        content = str(raw_msg.get("content", raw_msg.get("text", raw_msg.get("message", "")))).strip()
        seq = int(raw_msg.get("sequence_number", raw_msg.get("seq", idx + 1)))
        ts_offset = raw_msg.get("timestamp_offset_ms", raw_msg.get("offset_ms"))

        if not content:
            processed_messages.append(ProcessedMessage(
                sequence_number=seq,
                speaker=speaker,
                content="",
                redacted_content=None,
                has_pii=False,
                timestamp_offset_ms=ts_offset,
                is_empty=True,
            ))
            continue

        has_pii = False
        redacted = None
        if settings.PII_REDACTION_ENABLED:
            has_pii = detect_pii(content)
            if has_pii:
                redacted = redact_pii(content)
                any_pii = True

        processed_messages.append(ProcessedMessage(
            sequence_number=seq,
            speaker=speaker,
            content=content,
            redacted_content=redacted,
            has_pii=has_pii,
            timestamp_offset_ms=ts_offset,
            is_empty=False,
        ))

    # Sort by sequence number
    processed_messages.sort(key=lambda m: m.sequence_number)

    agent_messages = [m for m in processed_messages if m.speaker in ("AGENT", "AI", "BOT")]
    is_incomplete = len(agent_messages) == 0 or len(processed_messages) < 2

    # Detect language (basic heuristic; langdetect optional)
    language = _detect_language(processed_messages)

    return ProcessedTranscript(
        messages=processed_messages,
        language=language,
        total_messages=len(processed_messages),
        agent_message_count=len(agent_messages),
        is_valid=len(errors) == 0,
        is_incomplete=is_incomplete,
        validation_errors=errors,
        has_pii=any_pii,
    )


def _parse_text_transcript(text: str) -> list[dict]:
    """Parse simple text format: 'SPEAKER: message' per line."""
    messages = []
    lines = text.strip().split("\n")
    seq = 1
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Match "SPEAKER: content" or "[SPEAKER]: content"
        m = re.match(r'^\[?([A-Za-z_]+)\]?\s*:\s*(.+)$', line)
        if m:
            messages.append({
                "sequence_number": seq,
                "speaker": m.group(1).upper(),
                "content": m.group(2).strip(),
            })
            seq += 1
        else:
            # Continuation or unknown format
            if messages:
                messages[-1]["content"] += " " + line
    return messages


def _detect_language(messages: list[ProcessedMessage]) -> str:
    try:
        from langdetect import detect
        all_text = " ".join(m.content for m in messages[:5] if not m.is_empty)
        if all_text:
            return detect(all_text)
    except Exception:
        pass
    return "en"
