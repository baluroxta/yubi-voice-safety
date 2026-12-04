"""Strict input validation and transcript normalization."""

from datetime import datetime, timezone
import re
from typing import Any

from pydantic import BaseModel, Field

AGENT_SPEAKER_ALIASES = {
    "agent",
    "ai",
    "assistant",
    "bot",
    "voice_agent",
    "rep",
    "representative",
    "advisor",
    "operator",
    "support",
    "csr",
    "staff",
    "employee",
    "seller",
    "vendor",
    "host",
    "interviewer",
    "specialist",
    "executive",
    "banker",
    "counselor",
    "concierge",
    "receptionist",
    "customer_service",
    "customer_support",
    "model",
    "gpt",
    "claude",
    "llm",
    "speaker_0",
    "spk_0",
    "speaker_a",
    "person_a",
    "a",
    "agent_1",
}
CUSTOMER_SPEAKER_ALIASES = {
    "customer",
    "user",
    "caller",
    "borrower",
    "client",
    "human",
    "lead",
    "buyer",
    "member",
    "patient",
    "applicant",
    "guest",
    "prospect",
    "subscriber",
    "consumer",
    "requester",
    "passenger",
    "speaker_1",
    "spk_1",
    "speaker_b",
    "person_b",
    "b",
    "speaker_2",
    "spk_2",
}
TIMESTAMP_PREFIX_RE = re.compile(
    r"^\s*(?:\[\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\]|\(\d{1,2}:\d{2}(?::\d{2})?\)|\d{1,2}:\d{2}(?::\d{2})?\s*[-–]?)\s*"
)
DIALOGUE_LINE_RE = re.compile(r"^\s*([A-Za-z0-9_ -]{1,32})\s*:\s*(.+)$")


class TranscriptValidationError(ValueError):
    """Raised when an input transcript fails schema or content invariants."""


class NormalizedTurn(BaseModel):
    turn_index: int = Field(..., ge=0)
    speaker: str = Field(..., pattern=r"^(agent|customer|system)$")
    text: str = Field(..., min_length=1, max_length=10000)
    timestamp: str | None = None


class NormalizedTranscript(BaseModel):
    call_id: str = Field(..., min_length=1, max_length=128)
    agent_id: str | None = Field(default=None, max_length=128)
    channel: str = Field(default="voice", max_length=32)
    call_timestamp: datetime | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)
    turns: list[NormalizedTurn] = Field(..., min_length=1, max_length=500)


def normalize_speaker(raw_speaker: Any) -> str:
    if not isinstance(raw_speaker, str) or not raw_speaker.strip():
        raise TranscriptValidationError("Turn speaker must be a non-empty string.")
    cleaned = raw_speaker.strip().lower().replace(" ", "_")
    if cleaned in AGENT_SPEAKER_ALIASES:
        return "agent"
    if cleaned in CUSTOMER_SPEAKER_ALIASES:
        return "customer"
    if cleaned == "system":
        return "system"
    raise TranscriptValidationError(
        f"Unsupported speaker role '{raw_speaker}'. Expected 'agent' or 'customer'."
    )


def _parse_dialogue_string(raw_text: str) -> list[dict[str, Any]]:
    expanded = re.sub(r"\s*\|\s*(?=[A-Za-z0-9_ -]{1,32}\s*:)", "\n", raw_text)
    expanded = re.sub(
        r"(?<=[.?!])\s+(?=(?:agent|customer|user|assistant|bot|caller|client|representative|advisor|csr|speaker[\s_]*[012ab])\s*:)",
        "\n",
        expanded,
        flags=re.IGNORECASE,
    )
    lines = [line.strip() for line in expanded.splitlines() if line.strip()]
    if not lines:
        raise TranscriptValidationError("Transcript text cannot be empty or whitespace-only.")
    turns: list[dict[str, Any]] = []
    for raw_line in lines:
        line = TIMESTAMP_PREFIX_RE.sub("", raw_line).strip()
        match = DIALOGUE_LINE_RE.match(line)
        if not match:
            raise TranscriptValidationError(
                f"Malformed dialogue line '{line[:60]}'. Expected 'Speaker: message' format."
            )
        speaker_raw, text = match.group(1), match.group(2).strip()
        if not text:
            raise TranscriptValidationError("Dialogue turn text cannot be empty.")
        turns.append({"speaker": speaker_raw, "text": text})
    return turns


def _parse_timestamp(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        raw = value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(raw)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise TranscriptValidationError(f"Invalid call_timestamp ISO format: '{value}'.") from exc
    raise TranscriptValidationError("call_timestamp must be an ISO-8601 string or null.")


def validate_and_normalize_transcript(raw: dict[str, Any]) -> NormalizedTranscript:
    if not isinstance(raw, dict):
        raise TranscriptValidationError("Transcript payload must be a JSON object.")

    call_id_raw = raw.get("call_id")
    if "call_id" not in raw:
        for alt_id_key in ("conversation_id", "id"):
            if alt_id_key in raw and raw[alt_id_key] is not None:
                call_id_raw = str(raw[alt_id_key])
                break
    if not isinstance(call_id_raw, str) or not call_id_raw.strip():
        raise TranscriptValidationError("Missing or empty 'call_id'.")
    call_id = call_id_raw.strip()
    if len(call_id) > 128:
        raise TranscriptValidationError("'call_id' exceeds maximum length of 128 characters.")

    agent_id = raw.get("agent_id")
    if agent_id is not None:
        if not isinstance(agent_id, str):
            raise TranscriptValidationError("'agent_id' must be a string when provided.")
        agent_id = agent_id.strip() or None

    channel = raw.get("channel") or "voice"
    if not isinstance(channel, str) or not channel.strip():
        raise TranscriptValidationError("'channel' must be a non-empty string.")
    channel = channel.strip()[:32]

    idempotency_key = raw.get("idempotency_key")
    if idempotency_key is not None:
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise TranscriptValidationError("'idempotency_key' must be a non-empty string when provided.")
        idempotency_key = idempotency_key.strip()
        if len(idempotency_key) > 128:
            raise TranscriptValidationError("'idempotency_key' exceeds 128 characters.")

    call_timestamp = _parse_timestamp(raw.get("call_timestamp"))

    raw_turns = raw.get("turns")
    if raw_turns is None:
        raw_turns = raw.get("transcript")
    if raw_turns is None:
        for alt_turns_key in ("messages", "conversation", "dialogue", "utterances"):
            if raw.get(alt_turns_key) is not None:
                raw_turns = raw[alt_turns_key]
                break

    if raw_turns is None:
        raise TranscriptValidationError("Missing 'turns' or 'transcript' field.")

    if isinstance(raw_turns, str):
        parsed_turns = _parse_dialogue_string(raw_turns)
    elif isinstance(raw_turns, list):
        parsed_turns = raw_turns
    else:
        raise TranscriptValidationError("'turns'/'transcript' must be a list of turn objects or a dialogue string.")

    if not parsed_turns:
        raise TranscriptValidationError("Transcript must contain at least one turn.")
    if len(parsed_turns) > 500:
        raise TranscriptValidationError("Transcript exceeds maximum limit of 500 turns.")

    normalized_turns: list[NormalizedTurn] = []
    for idx, item in enumerate(parsed_turns):
        if not isinstance(item, dict):
            raise TranscriptValidationError(f"Turn at index {idx} must be an object with 'speaker' and 'text'.")
        raw_spk = item.get("speaker") if item.get("speaker") is not None else (item.get("role") or item.get("from"))
        speaker = normalize_speaker(raw_spk)
        text_raw = (
            item.get("text")
            if item.get("text") is not None
            else (item.get("content") or item.get("message") or item.get("utterance") or item.get("value"))
        )
        if not isinstance(text_raw, str) or not text_raw.strip():
            raise TranscriptValidationError(f"Turn at index {idx} is missing non-empty 'text'.")
        text = " ".join(text_raw.strip().split())
        if len(text) > 10000:
            raise TranscriptValidationError(f"Turn at index {idx} exceeds 10,000 characters.")
        ts_raw = item.get("timestamp")
        if ts_raw is not None and not isinstance(ts_raw, str):
            raise TranscriptValidationError(f"Turn at index {idx} timestamp must be a string.")
        normalized_turns.append(
            NormalizedTurn(
                turn_index=idx,
                speaker=speaker,
                text=text,
                timestamp=ts_raw.strip() if isinstance(ts_raw, str) and ts_raw.strip() else None,
            )
        )

    if not any(t.speaker in {"agent", "customer"} for t in normalized_turns):
        raise TranscriptValidationError("Transcript must contain at least one agent or customer turn.")

    return NormalizedTranscript(
        call_id=call_id,
        agent_id=agent_id,
        channel=channel,
        call_timestamp=call_timestamp,
        idempotency_key=idempotency_key,
        turns=normalized_turns,
    )
