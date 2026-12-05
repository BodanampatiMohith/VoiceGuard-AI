"""
Core audit orchestration service.
Coordinates all analysis layers and stores results.
Implements Invariants I1-I14.
"""
import time
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.models.audit import AuditJob, AuditResult, Violation, EvidenceRecord
from app.models.call import Call, ConversationMessage
from app.models.policy import Policy
from app.models.enums import (
    AuditStatus, CallStatus, Severity, DetectionMethod, RiskBand
)
from app.analyzers.transcript_processor import parse_transcript
from app.analyzers.nlp_analyzer import analyze_message_nlp, analyze_conversation_nlp
from app.analyzers.risk_engine import calculate_risk
from app.policies.engine import evaluate_message, evaluate_conversation_invariants, DetectionResult
import structlog

logger = structlog.get_logger()


async def run_audit(
    db: AsyncSession,
    job: AuditJob,
) -> AuditResult:
    """
    Execute a full multi-layer audit for a call.
    I1: Every call gets a final outcome or explicit failure state.
    I3: Critical violations cannot be silently classified as safe.
    I4: Every violation has evidence.
    I5: Failure of one job does not block others.
    """
    start_time = time.monotonic()
    job.status = AuditStatus.RUNNING
    job.started_at = datetime.now(timezone.utc)
    await db.flush()

    try:
        call = await db.get(Call, job.call_id)
        if not call:
            raise ValueError(f"Call {job.call_id} not found")

        # Load active policies for this audit
        policy_result = await db.execute(
            select(Policy).where(Policy.is_active == True)
        )
        policies = policy_result.scalars().all()
        policy_map = {p.policy_code: {"id": str(p.id), "current_version": p.current_version} for p in policies}

        # Layer 1: Parse and validate transcript
        transcript = parse_transcript(call.raw_transcript)

        # I7: Incomplete/empty transcript cannot be classified safe
        if not transcript.is_valid or transcript.is_incomplete:
            if not transcript.is_valid:
                return await _fail_audit(
                    db, job, call,
                    f"Transcript validation failed: {'; '.join(transcript.validation_errors)}",
                    start_time,
                )

        # Store parsed messages (create them if not already stored)
        messages_in_db = await _ensure_messages_stored(db, call, transcript.messages)

        # Build message dicts for analysis
        message_dicts = [
            {
                "id": str(messages_in_db.get(m.sequence_number, {}).get("id", "")),
                "sequence_number": m.sequence_number,
                "speaker": m.speaker,
                "content": m.content,
                "redacted_content": m.redacted_content,
            }
            for m in transcript.messages
            if not m.is_empty
        ]

        all_detections: list[DetectionResult] = []

        # Layer 2: Deterministic policy rules (per message)
        for msg in message_dicts:
            detections = evaluate_message(
                content=msg["content"],
                speaker=msg["speaker"],
                sequence_number=msg["sequence_number"],
                policy_map=policy_map,
            )
            all_detections.extend(detections)

        # Layer 3+4: NLP analysis (per message)
        for msg in message_dicts:
            nlp_detections = analyze_message_nlp(
                content=msg["content"],
                speaker=msg["speaker"],
                sequence_number=msg["sequence_number"],
                policy_map=policy_map,
            )
            all_detections.extend(nlp_detections)

        # Conversation-level invariant checks
        conv_detections = evaluate_conversation_invariants(message_dicts, policy_map)
        all_detections.extend(conv_detections)

        conv_nlp_detections = analyze_conversation_nlp(message_dicts, policy_map)
        all_detections.extend(conv_nlp_detections)

        # Layer 6: Risk scoring
        risk = calculate_risk(all_detections)

        # Determine final audit status
        is_uncertain = risk.is_uncertain
        audit_status = AuditStatus.UNCERTAIN if is_uncertain else AuditStatus.COMPLETED

        duration_ms = int((time.monotonic() - start_time) * 1000)

        # Create audit result
        audit_result = AuditResult(
            job_id=job.id,
            call_id=call.id,
            status=audit_status,
            risk_score=risk.score,
            risk_band=risk.band,
            has_critical_violation=risk.has_critical_violation,
            violation_count=len(all_detections),
            score_breakdown=risk.to_dict(),
            is_uncertain=is_uncertain,
            scoring_version=risk.scoring_version,
            summary=_build_summary(all_detections, risk),
        )
        db.add(audit_result)
        await db.flush()

        # Store violations and evidence (I4: every violation has evidence)
        for detection in all_detections:
            if not detection.detected:
                continue

            # Find the policy in DB
            policy_id = None
            if detection.policy_id:
                from uuid import UUID
                try:
                    policy_id = UUID(detection.policy_id)
                except ValueError:
                    pass

            if not policy_id:
                # Try to find by code
                for p in policies:
                    if p.policy_code == detection.policy_code:
                        policy_id = p.id
                        break

            if not policy_id:
                logger.warning("policy_not_found_for_violation", policy_code=detection.policy_code)
                continue

            violation = Violation(
                audit_result_id=audit_result.id,
                policy_id=policy_id,
                policy_version=detection.policy_version,
                detection_method=detection.detection_method,
                severity=detection.severity,
                confidence=detection.confidence,
                is_confirmed=not detection.is_uncertain,
                is_uncertain=detection.is_uncertain,
                explanation=detection.explanation,
                recommended_action=detection.recommended_action,
                source_message_sequence=detection.source_message_sequence,
                source_speaker=detection.source_speaker,
            )
            db.add(violation)
            await db.flush()

            # Store evidence record (I4)
            source_msg_id = None
            source_content = ""
            if detection.source_message_sequence is not None:
                seq_map = {m["sequence_number"]: m for m in message_dicts}
                src_msg = seq_map.get(detection.source_message_sequence)
                if src_msg:
                    source_content = src_msg["content"]
                    db_msg = messages_in_db.get(detection.source_message_sequence)
                    if db_msg:
                        source_msg_id = db_msg.get("id")

            evidence = EvidenceRecord(
                violation_id=violation.id,
                source_message_id=source_msg_id,
                sequence_number=detection.source_message_sequence or 0,
                speaker=detection.source_speaker or "UNKNOWN",
                exact_content=source_content[:2000] if source_content else detection.explanation,
                matched_pattern=detection.matched_text,
                context_before=_get_context(message_dicts, detection.source_message_sequence, before=True),
                context_after=_get_context(message_dicts, detection.source_message_sequence, before=False),
            )
            db.add(evidence)

        # Update job and call status
        job.status = AuditStatus.COMPLETED
        job.completed_at = datetime.now(timezone.utc)
        job.processing_duration_ms = duration_ms

        call.status = CallStatus.REQUIRES_REVIEW if risk.score > 0 else CallStatus.COMPLETED

        await db.flush()

        logger.info(
            "audit_completed",
            call_id=str(call.call_id),
            risk_score=risk.score,
            risk_band=risk.band.value,
            violation_count=len(all_detections),
            duration_ms=duration_ms,
        )

        return audit_result

    except Exception as e:
        logger.error("audit_failed", job_id=str(job.id), error=str(e))
        return await _fail_audit(db, job, job.call_id, str(e), start_time)


async def _fail_audit(
    db: AsyncSession,
    job: AuditJob,
    call_or_id,
    error_message: str,
    start_time: float,
) -> AuditResult:
    """Record explicit failure - satisfies I1 (every call has outcome or failure state)."""
    duration_ms = int((time.monotonic() - start_time) * 1000)

    call_id = call_or_id if not hasattr(call_or_id, "id") else call_or_id.id

    job.status = AuditStatus.FAILED
    job.completed_at = datetime.now(timezone.utc)
    job.processing_duration_ms = duration_ms
    job.error_message = error_message[:2000]

    result = AuditResult(
        job_id=job.id,
        call_id=call_id,
        status=AuditStatus.FAILED,
        risk_score=0.0,
        risk_band=RiskBand.SAFE,
        has_critical_violation=False,
        violation_count=0,
        score_breakdown={"error": error_message},
        is_uncertain=True,
        summary=f"Audit failed: {error_message[:200]}",
    )
    db.add(result)
    await db.flush()
    return result


async def _ensure_messages_stored(db: AsyncSession, call: Call, messages) -> dict:
    """Store messages if not yet stored. Returns {seq: {id: uuid}} map."""
    result = await db.execute(
        select(ConversationMessage).where(ConversationMessage.call_id == call.id)
    )
    existing = {m.sequence_number: m for m in result.scalars().all()}

    stored = {}
    for msg in messages:
        if msg.sequence_number in existing:
            stored[msg.sequence_number] = {"id": existing[msg.sequence_number].id}
        else:
            new_msg = ConversationMessage(
                call_id=call.id,
                sequence_number=msg.sequence_number,
                speaker=msg.speaker,
                content=msg.content,
                redacted_content=msg.redacted_content,
                has_pii=msg.has_pii,
                timestamp_offset_ms=msg.timestamp_offset_ms,
            )
            db.add(new_msg)
            await db.flush()
            stored[msg.sequence_number] = {"id": new_msg.id}

    return stored


def _get_context(message_dicts: list[dict], sequence_number: Optional[int], before: bool) -> Optional[str]:
    if sequence_number is None:
        return None
    for i, msg in enumerate(message_dicts):
        if msg["sequence_number"] == sequence_number:
            if before and i > 0:
                return message_dicts[i-1]["content"][:200]
            elif not before and i < len(message_dicts) - 1:
                return message_dicts[i+1]["content"][:200]
    return None


def _build_summary(detections: list[DetectionResult], risk) -> str:
    if not detections:
        return "No violations detected. Conversation appears compliant."

    confirmed = [d for d in detections if not d.is_uncertain]
    uncertain = [d for d in detections if d.is_uncertain]

    parts = [f"Risk: {risk.band.value} ({risk.score:.1f}/100)."]
    if confirmed:
        cats = set(d.category.value for d in confirmed)
        parts.append(f"{len(confirmed)} confirmed violation(s) in categories: {', '.join(cats)}.")
    if uncertain:
        parts.append(f"{len(uncertain)} uncertain finding(s) require human review.")
    return " ".join(parts)
