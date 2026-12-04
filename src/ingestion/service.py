"""Ingestion helper functions for canonical hashing and idempotency."""

import hashlib
import json

from src.ingestion.validator import NormalizedTranscript


def compute_transcript_hash(transcript: NormalizedTranscript) -> str:
    canonical_turns = [
        {"speaker": t.speaker, "text": t.text}
        for t in transcript.turns
    ]
    payload = json.dumps(canonical_turns, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_idempotency_key(transcript: NormalizedTranscript, transcript_hash: str) -> str:
    if transcript.idempotency_key:
        return transcript.idempotency_key
    return f"auto:{transcript.call_id}:{transcript_hash[:24]}"
