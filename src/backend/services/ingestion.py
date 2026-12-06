"""Data ingestion service for JSON and CSV voice-agent call transcripts."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.backend.core.exceptions import ValidationError
from src.backend.core.security import compute_transcript_hash, sanitize_text
from src.backend.models.entities import Agent, AuditLog, Call
from src.backend.schemas.models import CallIngestItem, CallUploadResponse


def parse_timestamp(raw_ts: datetime | str) -> datetime:
    """Validate and normalize ISO-8601 or common timestamp strings to UTC datetime."""
    if isinstance(raw_ts, datetime):
        dt = raw_ts
    elif isinstance(raw_ts, str):
        text = raw_ts.strip()
        if not text:
            raise ValidationError("Timestamp cannot be empty.")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValidationError(f"Invalid timestamp format: '{raw_ts}'") from exc
    else:
        raise ValidationError("Invalid timestamp type.")

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_transcript(raw_transcript: Any) -> tuple[str, list[dict[str, Any]]]:
    """Normalize string or turn-list transcripts into plain text and structured turns."""
    if raw_transcript is None:
        raise ValidationError("Transcript is required.")

    turns: list[dict[str, Any]] = []

    if isinstance(raw_transcript, str):
        stripped = raw_transcript.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            try:
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    raw_transcript = parsed
            except json.JSONDecodeError:
                pass

    if isinstance(raw_transcript, list):
        lines: list[str] = []
        for idx, item in enumerate(raw_transcript):
            if hasattr(item, "model_dump"):
                item = item.model_dump()
            if not isinstance(item, dict):
                raise ValidationError(f"Transcript turn {idx} must be an object.")
            speaker = sanitize_text(str(item.get("speaker", "")), max_length=64) or "Speaker"
            text = sanitize_text(str(item.get("text", "")), max_length=20_000)
            if not text:
                raise ValidationError(f"Transcript turn {idx} has empty text.")
            turn_obj = {"speaker": speaker, "text": text}
            if item.get("timestamp"):
                turn_obj["timestamp"] = str(item["timestamp"])
            turns.append(turn_obj)
            lines.append(f"{speaker}: {text}")
        combined = "\n".join(lines).strip()
        if not combined:
            raise ValidationError("Transcript cannot be empty.")
        return combined, turns

    if isinstance(raw_transcript, str):
        cleaned = sanitize_text(raw_transcript, max_length=100_000)
        if not cleaned:
            raise ValidationError("Transcript cannot be empty or whitespace.")
        for line in cleaned.splitlines():
            line_s = line.strip()
            if not line_s:
                continue
            if ":" in line_s:
                speaker, msg = line_s.split(":", 1)
                if len(speaker.strip()) <= 32 and msg.strip():
                    turns.append({"speaker": speaker.strip(), "text": msg.strip()})
                    continue
            turns.append({"speaker": "Utterance", "text": line_s})
        return cleaned, turns

    raise ValidationError("Transcript must be a string or a list of speaker turns.")


def ensure_agent_exists(db: Session, agent_id: str, metadata: dict[str, Any] | None = None) -> Agent:
    """Lookup or register an agent record automatically during ingestion."""
    agent = db.scalar(select(Agent).where(Agent.agent_id == agent_id))
    if agent is not None:
        return agent

    meta = metadata or {}
    agent = Agent(
        agent_id=agent_id,
        name=sanitize_text(str(meta.get("agent_name") or f"Voice Agent {agent_id}"), max_length=128),
        department=sanitize_text(str(meta.get("department") or "financial_services"), max_length=64),
        tier=sanitize_text(str(meta.get("tier") or "production"), max_length=32),
        status="active",
    )
    db.add(agent)
    db.flush()
    return agent


def ingest_calls(
    db: Session,
    raw_items: list[dict[str, Any] | CallIngestItem],
    source_format: str = "json",
    actor: str = "ingestion_api",
) -> CallUploadResponse:
    """Validate, normalize, deduplicate, and persist a batch of call transcripts."""
    if not raw_items:
        raise ValidationError("No call records provided for ingestion.")

    ingested_ids: list[str] = []
    duplicates: list[str] = []
    errors: list[dict[str, str]] = []
    seen_in_batch: set[str] = set()

    # Pre-fetch existing call_ids in batch for fast duplicate detection
    candidate_ids = [
        str(item.call_id if isinstance(item, CallIngestItem) else item.get("call_id", "")).strip()
        for item in raw_items
    ]
    existing_ids = set(
        db.scalars(select(Call.call_id).where(Call.call_id.in_([c for c in candidate_ids if c]))).all()
    )

    for index, raw in enumerate(raw_items):
        raw_dict = raw.model_dump() if isinstance(raw, CallIngestItem) else dict(raw)
        raw_call_id = sanitize_text(str(raw_dict.get("call_id") or ""), max_length=64)

        if not raw_call_id:
            errors.append({"index": str(index), "call_id": "", "error": "Missing required field: call_id"})
            continue

        if raw_call_id in seen_in_batch or raw_call_id in existing_ids:
            duplicates.append(raw_call_id)
            continue

        agent_id = sanitize_text(str(raw_dict.get("agent_id") or ""), max_length=64)
        if not agent_id:
            errors.append({"index": str(index), "call_id": raw_call_id, "error": "Missing required field: agent_id"})
            continue

        customer_id = sanitize_text(
            str(raw_dict.get("customer_id") or f"CUST_{raw_call_id}"), max_length=64
        )
        raw_ts = raw_dict.get("timestamp") or raw_dict.get("call_timestamp")
        if not raw_ts:
            errors.append({"index": str(index), "call_id": raw_call_id, "error": "Missing required field: timestamp"})
            continue

        try:
            call_ts = parse_timestamp(raw_ts)
            transcript_raw = raw_dict.get("transcript") if "transcript" in raw_dict else raw_dict.get("transcript_text")
            transcript_text, transcript_turns = normalize_transcript(transcript_raw)
        except ValidationError as exc:
            errors.append({"index": str(index), "call_id": raw_call_id, "error": exc.message})
            continue

        raw_meta = raw_dict.get("metadata") or raw_dict.get("call_metadata") or {}
        if isinstance(raw_meta, str):
            try:
                raw_meta = json.loads(raw_meta) if raw_meta.strip() else {}
            except json.JSONDecodeError:
                raw_meta = {"raw_metadata": sanitize_text(raw_meta, max_length=1000)}
        if not isinstance(raw_meta, dict):
            raw_meta = {}

        ensure_agent_exists(db, agent_id, raw_meta)

        call = Call(
            call_id=raw_call_id,
            agent_id=agent_id,
            customer_id=customer_id,
            call_timestamp=call_ts,
            transcript_text=transcript_text,
            transcript_turns=transcript_turns,
            call_metadata=raw_meta,
            source_format=source_format,
            transcript_hash=compute_transcript_hash(transcript_text),
            evaluation_status="pending",
        )
        db.add(call)
        seen_in_batch.add(raw_call_id)
        ingested_ids.append(raw_call_id)

    if ingested_ids:
        db.add(
            AuditLog(
                event_id=f"EVT_{uuid.uuid4().hex[:12].upper()}",
                entity_type="call",
                entity_id=ingested_ids[0] if len(ingested_ids) == 1 else f"BATCH_{len(ingested_ids)}",
                action="calls_ingested",
                actor=actor,
                details={
                    "source_format": source_format,
                    "ingested_count": len(ingested_ids),
                    "duplicate_count": len(duplicates),
                    "rejected_count": len(errors),
                },
            )
        )
        db.commit()

    return CallUploadResponse(
        ingested_count=len(ingested_ids),
        duplicate_count=len(duplicates),
        rejected_count=len(errors),
        ingested_call_ids=ingested_ids,
        duplicates=duplicates,
        errors=errors,
    )


def parse_csv_upload(content_bytes: bytes) -> list[dict[str, Any]]:
    """Decode and parse CSV bytes into raw call dictionaries."""
    try:
        text = content_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("CSV file must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationError("CSV file is empty or missing header row.")

    rows = [dict(row) for row in reader]
    if not rows:
        raise ValidationError("CSV file contains no data rows.")
    return rows


def parse_json_upload(content_bytes: bytes) -> list[dict[str, Any]]:
    """Decode and parse JSON bytes (array or {'calls': [...]}) into raw call dictionaries."""
    try:
        payload = json.loads(content_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError(f"Malformed JSON payload: {exc}") from exc

    if isinstance(payload, dict):
        if "calls" in payload and isinstance(payload["calls"], list):
            items = payload["calls"]
        elif "call_id" in payload:
            items = [payload]
        else:
            raise ValidationError("JSON object must contain a 'calls' array or a single call object.")
    elif isinstance(payload, list):
        items = payload
    else:
        raise ValidationError("JSON payload must be an array of calls or an object with 'calls'.")

    if not items:
        raise ValidationError("JSON payload contains zero calls.")
    return [item if isinstance(item, dict) else {} for item in items]
