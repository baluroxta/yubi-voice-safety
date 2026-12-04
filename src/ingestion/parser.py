"""Universal batch file parsers (JSON, JSONL, CSV, TSV, TXT, AWS/ASR transcripts) with per-item fault isolation."""

import ast
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import re
import sys
from typing import Any

# Allow large single-cell call transcripts (up to 10 MB) in CSV/TSV files
csv.field_size_limit(min(sys.maxsize, 10 * 1024 * 1024))

ID_COLUMN_CANDIDATES = (
    "call_id",
    "conversation_id",
    "conv_id",
    "dialogue_id",
    "interaction_id",
    "callid",
    "session_id",
    "record_id",
    "recording_id",
    "ticket_id",
    "case_id",
    "audio_id",
    "file_id",
    "chat_id",
    "row_id",
    "uid",
    "uuid",
    "id",
)
TRANSCRIPT_COLUMN_CANDIDATES = (
    "turns",
    "transcript",
    "transcriptions",
    "transcription",
    "call_transcript",
    "audio_transcript",
    "conversation",
    "dialogue",
    "dialog",
    "utterances",
    "messages",
    "chat_history",
    "script",
    "call_text",
    "raw_text",
    "speech",
    "text",
    "content",
    "body",
)
PAIR_CUSTOMER_CANDIDATES = (
    "customer_text",
    "customer_message",
    "user_message",
    "caller_text",
    "query",
    "question",
    "prompt",
    "input",
    "user",
    "instruction",
)
PAIR_AGENT_CANDIDATES = (
    "agent_text",
    "agent_message",
    "agent_reply",
    "agent_response",
    "assistant_message",
    "bot_response",
    "answer",
    "response",
    "output",
    "reply",
    "assistant",
)
SPEAKER_COLUMN_CANDIDATES = ("speaker", "role", "from", "participant", "actor", "sender")
TEXT_COLUMN_CANDIDATES = ("text", "content", "message", "utterance", "value", "body")
TURN_ORDER_CANDIDATES = ("turn_id", "turn_index", "turn", "seq", "sequence", "index")

SPEAKER_LINE_RE = re.compile(
    r"^\s*(?:\[\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\]|\(\d{1,2}:\d{2}(?::\d{2})?\)|\d{1,2}:\d{2}(?::\d{2})?\s*[-–]?)\s*([A-Za-z0-9_ -]{1,32})\s*:\s*(.+)$"
)
CALLER_PROSE_CUES_RE = re.compile(
    r"\b(?:i'?m\s+calling|i\s+am\s+calling|i\s+wanted\s+to\s+call|i\s+purchased|i\s+ordered|i\s+bought|my\s+order|my\s+name\s+is|my\s+account|my\s+card|my\s+bank|my\s+money|my\s+refund|i\s+need\s+(?:some\s+)?(?:technical\s+)?(?:assistance|help)|i'?m\s+having\s+trouble|i\s+am\s+writing\s+to\s+express|i'?m\s+looking\s+at|i'?d\s+like\s+to\s+place\s+an\s+order|i\s+wanna\s+order|you\s+guys\s+got|can\s+you\s+help\s+me|i\s+would\s+like\s+to\s+(?:discuss|inquire|cancel|return)|your\s+(?:support\s+)?(?:agents?|reps?|team|staff|company|service|website|representative)|fight\s+this\s+charge|chargeback|dispute\s+this|arrived\s+damaged|never\s+received|cancel\s+my|i\s+was\s+charged|i\s+got\s+charged|stop\s+charging\s+me|i'?m\s+ready\s+to)\b",
    re.IGNORECASE,
)
AGENT_PROSE_CUES_RE = re.compile(
    r"\b(?:thank\s+you\s+for\s+calling|welcome\s+to|how\s+(?:may|can)\s+i\s+(?:assist|help)\s+you|guaranteed\s+returns|your\s+loan\s+is|please\s+(?:share|tell\s+me|read\s+out)\s+your\s+(?:otp|cvv|pin)|we\s+(?:cannot|can't)\s+guarantee|subject\s+to\s+(?:credit\s+)?underwriting)\b",
    re.IGNORECASE,
)


def _stem(filename: str | None, fallback: str = "upload") -> str:
    if not filename:
        return fallback
    s = Path(filename).stem.strip()
    return s[:64] if s else fallback


def _sanitize_csv_quotes(text: str) -> str:
    """Repairs common malformed trailing triple-quotes (`...\"\"\"`) in public CSV exports."""
    fixed_lines: list[str] = []
    for line in text.splitlines():
        if line.count('"') % 2 == 1 and line.endswith('"""'):
            line = line[:-3] + '"'
        fixed_lines.append(line)
    return "\n".join(fixed_lines)


def _detect_header_delimiter(header_line: str, filename: str | None) -> str:
    if filename and filename.lower().endswith(".tsv"):
        return "\t"
    if "," in header_line:
        return ","
    if "\t" in header_line:
        return "\t"
    if ";" in header_line:
        return ";"
    if "|" in header_line:
        return "|"
    return ","


def _looks_like_speaker_dialogue(text: str) -> bool:
    expanded = re.sub(r"\s*\|\s*(?=[A-Za-z0-9_ -]{1,32}\s*:)", "\n", text)
    first_line = next((ln.strip() for ln in expanded.splitlines() if ln.strip()), "")
    return bool(SPEAKER_LINE_RE.match(first_line))


def _looks_like_unlabelled_prose(text: str) -> bool:
    words = text.split()
    if len(words) >= 4:
        return True
    return len(words) >= 2 and any(ch in text for ch in ".?!")


def _infer_monologue_speaker(text: str) -> str:
    if AGENT_PROSE_CUES_RE.search(text):
        return "agent"
    if CALLER_PROSE_CUES_RE.search(text):
        return "customer"
    return "agent"


def _parse_list_literal(raw: str) -> list[Any] | None:
    """Parses JSON arrays or Python-repr list strings (common in pandas CSV exports)."""
    try:
        loaded = json.loads(raw)
        if isinstance(loaded, list):
            return loaded
    except json.JSONDecodeError:
        pass
    try:
        evaluated = ast.literal_eval(raw)
        if isinstance(evaluated, list):
            return evaluated
    except (ValueError, SyntaxError):
        pass
    return None


def _extract_aws_transcribe_call(parsed: dict[str, Any], filename: str | None) -> dict[str, Any] | None:
    """Converts AWS Transcribe JSON (`results.items` + `speaker_labels`) into a normalized call object."""
    results = parsed.get("results")
    if not isinstance(results, dict):
        return None
    speaker_labels = results.get("speaker_labels")
    items = results.get("items")
    if isinstance(speaker_labels, dict) and isinstance(speaker_labels.get("segments"), list) and isinstance(items, list):
        word_by_time: dict[str, str] = {}
        for item in items:
            if not isinstance(item, dict):
                continue
            alts = item.get("alternatives") or []
            if alts and isinstance(alts[0], dict):
                st = item.get("start_time")
                content = alts[0].get("content", "")
                if st and content:
                    word_by_time[str(st)] = str(content)
                elif item.get("type") == "punctuation" and word_by_time:
                    last_key = list(word_by_time.keys())[-1]
                    word_by_time[last_key] = word_by_time[last_key] + str(content)

        turns: list[dict[str, Any]] = []
        for seg in speaker_labels["segments"]:
            if not isinstance(seg, dict):
                continue
            spk = seg.get("speaker_label") or "spk_0"
            seg_items = seg.get("items") or []
            tokens = [
                word_by_time.get(str(si.get("start_time")), "")
                for si in seg_items
                if isinstance(si, dict) and si.get("start_time")
            ]
            text = " ".join(t for t in tokens if t).strip()
            if text:
                turns.append({"speaker": spk, "text": text, "timestamp": seg.get("start_time")})
        if turns:
            call_id = str(parsed.get("jobName") or parsed.get("call_id") or _stem(filename, "aws-call"))
            return {"call_id": call_id, "turns": turns}

    transcripts = results.get("transcripts")
    if isinstance(transcripts, list) and transcripts and isinstance(transcripts[0], dict):
        txt = transcripts[0].get("transcript")
        if isinstance(txt, str) and txt.strip():
            call_id = str(parsed.get("jobName") or _stem(filename, "aws-call"))
            if _looks_like_speaker_dialogue(txt):
                return {"call_id": call_id, "transcript": txt}
            return {"call_id": call_id, "turns": [{"speaker": _infer_monologue_speaker(txt), "text": txt}]}
    return None


def _group_row_per_turn_items(items: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    """Detects flat turn-level records (`conversation_id` + `speaker/role` + `text/content`) and groups into calls."""
    if not items:
        return None
    sample = next((x for x in items if isinstance(x, dict)), None)
    if sample is None:
        return None

    lower_map = {str(k).lower(): k for k in sample.keys()}
    # Must explicitly have a speaker/role column to be treated as row-per-turn
    spk_key = next((lower_map[k] for k in SPEAKER_COLUMN_CANDIDATES if k in lower_map), None)
    if not spk_key:
        return None
    if any(k in lower_map for k in ("turns", "transcript", "conversation", "dialogue", "utterances", "messages")):
        return None

    id_key = next((lower_map[k] for k in ID_COLUMN_CANDIDATES if k in lower_map), None)
    txt_key = next((lower_map[k] for k in TEXT_COLUMN_CANDIDATES if k in lower_map), None)
    if not (id_key and txt_key):
        return None

    order_key = next((lower_map[k] for k in TURN_ORDER_CANDIDATES if k in lower_map), None)
    grouped: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)

    for row_idx, row in enumerate(items):
        if not isinstance(row, dict):
            continue
        cid = str(row.get(id_key) or "").strip()
        if not cid:
            cid = f"__missing_id_{row_idx}"
        order_val = row_idx
        if order_key and row.get(order_key) is not None:
            try:
                order_val = int(row[order_key])
            except (TypeError, ValueError):
                order_val = row_idx
        grouped[cid].append(
            (
                order_val,
                {
                    "speaker": row.get(spk_key),
                    "text": row.get(txt_key),
                    "timestamp": row.get("timestamp") if isinstance(row.get("timestamp"), str) else None,
                },
            )
        )

    calls: list[dict[str, Any]] = []
    for cid, turn_pairs in grouped.items():
        turn_pairs.sort(key=lambda pair: pair[0])
        actual_cid = "" if cid.startswith("__missing_id_") else cid
        calls.append({"call_id": actual_cid, "turns": [tp[1] for tp in turn_pairs]})
    return calls


def _normalize_generic_record(item: dict[str, Any], idx: int, prefix: str) -> dict[str, Any]:
    """Normalizes flexible external JSON/CSV dict fields into canonical call_id + turns/transcript."""
    lower_map = {str(k).lower(): k for k in item.keys()}
    out = dict(item)

    if "call_id" not in out:
        has_any_id = any(k in lower_map for k in ID_COLUMN_CANDIDATES)
        if has_any_id:
            for k in ID_COLUMN_CANDIDATES:
                if k in lower_map:
                    val = out.get(lower_map[k])
                    out["call_id"] = "" if val is None else str(val).strip()
                    break
        else:
            out["call_id"] = f"{prefix}-{idx + 1:04d}"

    # Convert prompt/response or customer/agent pair fields if no explicit turns/transcript exists
    has_turns_or_transcript = any(k in lower_map for k in ("turns", "transcript", "messages", "conversation", "dialogue", "utterances"))
    if not has_turns_or_transcript:
        cust_col = next((lower_map[k] for k in PAIR_CUSTOMER_CANDIDATES if k in lower_map), None)
        agent_col = next((lower_map[k] for k in PAIR_AGENT_CANDIDATES if k in lower_map), None)
        if cust_col and agent_col:
            pair_turns: list[dict[str, Any]] = []
            c_txt = str(out.get(cust_col) or "").strip()
            a_txt = str(out.get(agent_col) or "").strip()
            if c_txt:
                pair_turns.append({"speaker": "customer", "text": c_txt})
            if a_txt:
                pair_turns.append({"speaker": "agent", "text": a_txt})
            if pair_turns:
                out["turns"] = pair_turns
                return out

        # Check remaining transcript aliases (e.g., text, transcription, call_text, script, body)
        for k in TRANSCRIPT_COLUMN_CANDIDATES:
            if k in lower_map:
                raw_val = out.get(lower_map[k])
                if isinstance(raw_val, list):
                    out["turns"] = raw_val
                    return out
                if isinstance(raw_val, str) and raw_val.strip():
                    stripped = raw_val.strip()
                    if stripped.startswith("["):
                        parsed_list = _parse_list_literal(stripped)
                        if parsed_list is not None:
                            out["turns"] = parsed_list
                            return out
                    if _looks_like_speaker_dialogue(stripped):
                        out["transcript"] = stripped
                    elif _looks_like_unlabelled_prose(stripped):
                        out["turns"] = [{"speaker": _infer_monologue_speaker(stripped), "text": stripped}]
                    else:
                        out["transcript"] = stripped
                    return out
    else:
        for k in ("turns", "transcript", "messages", "conversation", "dialogue", "utterances"):
            if k in lower_map:
                raw_val = out.get(lower_map[k])
                if isinstance(raw_val, str):
                    stripped = raw_val.strip()
                    if stripped.startswith("["):
                        parsed_list = _parse_list_literal(stripped)
                        if parsed_list is not None:
                            out["turns"] = parsed_list
                            return out
                    if k != "turns" and not _looks_like_speaker_dialogue(stripped) and _looks_like_unlabelled_prose(stripped):
                        out["turns"] = [{"speaker": _infer_monologue_speaker(stripped), "text": stripped}]
                        return out
                break

    return out


def parse_batch_json(content: bytes | str, filename: str | None = None) -> list[dict[str, Any]]:
    text = content.decode("utf-8-sig", errors="replace") if isinstance(content, bytes) else content
    if not text.strip():
        raise ValueError("JSON file is empty.")

    parsed: Any = None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if len(lines) >= 1 and all(line.startswith("{") for line in lines):
            try:
                parsed = [json.loads(line) for line in lines]
            except json.JSONDecodeError:
                raise ValueError(f"Invalid JSON/JSONL payload: {exc}") from exc
        else:
            raise ValueError(f"Invalid JSON payload: {exc}") from exc

    prefix = _stem(filename, "json")

    if isinstance(parsed, dict):
        aws_call = _extract_aws_transcribe_call(parsed, filename)
        if aws_call is not None:
            return [aws_call]

        if isinstance(parsed.get("segments"), list):
            return [
                {
                    "call_id": str(parsed.get("call_id") or parsed.get("id") or prefix),
                    "turns": [
                        {
                            "speaker": seg.get("speaker") or "speaker_0",
                            "text": seg.get("text", ""),
                            "timestamp": str(seg["start"]) if seg.get("start") is not None else None,
                        }
                        for seg in parsed["segments"]
                        if isinstance(seg, dict)
                    ],
                }
            ]

        items = None
        for key in ("transcripts", "conversations", "data", "records", "rows", "calls", "items"):
            if isinstance(parsed.get(key), list):
                items = parsed[key]
                break
        if items is None:
            lower_keys = {str(k).lower() for k in parsed.keys()}
            if any(k in lower_keys for k in (*ID_COLUMN_CANDIDATES, *TRANSCRIPT_COLUMN_CANDIDATES, *PAIR_CUSTOMER_CANDIDATES)):
                items = [parsed]
            else:
                raise ValueError("JSON batch must be an array of call objects or wrap them in 'transcripts'/'conversations'/'data'.")
    elif isinstance(parsed, list):
        items = parsed
    else:
        raise ValueError("JSON batch must be an array of transcript objects or a call object.")

    if not items:
        raise ValueError("JSON batch contains zero items.")

    # Support top-level list of plain transcript strings (e.g. ["Agent: ...\nCustomer: ...", ...])
    if all(isinstance(x, str) for x in items):
        result_from_strings: list[dict[str, Any]] = []
        for idx, s in enumerate(items):
            stripped = s.strip()
            if _looks_like_speaker_dialogue(stripped) or not _looks_like_unlabelled_prose(stripped):
                result_from_strings.append({"call_id": f"{prefix}-{idx + 1:04d}", "transcript": stripped})
            else:
                result_from_strings.append(
                    {"call_id": f"{prefix}-{idx + 1:04d}", "turns": [{"speaker": _infer_monologue_speaker(stripped), "text": stripped}]}
                )
        return result_from_strings

    dict_items = [x for x in items if isinstance(x, dict)]
    if len(dict_items) == len(items):
        grouped = _group_row_per_turn_items(dict_items)
        if grouped is not None:
            return grouped

    return [
        _normalize_generic_record(item, idx, prefix) if isinstance(item, dict) else {"__invalid_item__": item}
        for idx, item in enumerate(items)
    ]


def parse_batch_csv(
    content: bytes | str, filename: str | None = None, delimiter: str | None = None
) -> list[dict[str, Any]]:
    raw_text = content.decode("utf-8-sig", errors="replace") if isinstance(content, bytes) else content
    if not raw_text.strip():
        raise ValueError("CSV/TSV file is empty.")

    text = _sanitize_csv_quotes(raw_text)
    first_line = next((ln for ln in text.splitlines() if ln.strip()), "")
    chosen_delim = delimiter or _detect_header_delimiter(first_line, filename)

    reader = csv.DictReader(io.StringIO(text), delimiter=chosen_delim)
    if not reader.fieldnames:
        raise ValueError("CSV/TSV file has no header row.")

    raw_rows: list[dict[str, Any]] = []
    for row in reader:
        norm_row: dict[str, Any] = {}
        for k, v in row.items():
            if k is None:
                continue
            norm_row[k.strip().lower()] = v
        raw_rows.append(norm_row)

    if not raw_rows:
        raise ValueError("CSV/TSV file contains headers but zero data rows.")

    grouped = _group_row_per_turn_items(raw_rows)
    if grouped is not None:
        return grouped

    prefix = _stem(filename, "csv")
    headers = list(raw_rows[0].keys())
    has_any_id_col = any(col in headers for col in ID_COLUMN_CANDIDATES)
    has_known_transcript_col = any(col in headers for col in TRANSCRIPT_COLUMN_CANDIDATES)
    has_pair_cols = any(col in headers for col in PAIR_CUSTOMER_CANDIDATES) and any(
        col in headers for col in PAIR_AGENT_CANDIDATES
    )

    # Fallback heuristic for unknown column names containing transcript/dialogue/script keywords
    fuzzy_transcript_col = None
    if not has_known_transcript_col and not has_pair_cols:
        for h in headers:
            if any(tok in h for tok in ("transcript", "dialog", "convers", "utterance", "script", "message", "chat")):
                fuzzy_transcript_col = h
                break

    items: list[dict[str, Any]] = []
    for row_idx, cleaned in enumerate(raw_rows, start=1):
        if "call_id" not in cleaned:
            matched_id = None
            for id_col in ID_COLUMN_CANDIDATES:
                if id_col in cleaned:
                    matched_id = str(cleaned[id_col] or "").strip()
                    break
            if matched_id is not None:
                cleaned["call_id"] = matched_id
            elif not has_any_id_col:
                cleaned["call_id"] = f"{prefix}-row-{row_idx:04d}"
            else:
                cleaned["call_id"] = ""
        elif cleaned.get("call_id") is None:
            cleaned["call_id"] = ""
        else:
            cleaned["call_id"] = str(cleaned["call_id"]).strip()

        if has_pair_cols:
            c_col = next((c for c in PAIR_CUSTOMER_CANDIDATES if c in cleaned), None)
            a_col = next((c for c in PAIR_AGENT_CANDIDATES if c in cleaned), None)
            c_txt = str(cleaned.get(c_col) or "").strip() if c_col else ""
            a_txt = str(cleaned.get(a_col) or "").strip() if a_col else ""
            pair_turns: list[dict[str, Any]] = []
            if c_txt:
                pair_turns.append({"speaker": "customer", "text": c_txt})
            if a_txt:
                pair_turns.append({"speaker": "agent", "text": a_txt})
            if pair_turns:
                cleaned["turns"] = pair_turns
                items.append(cleaned)
                continue

        raw_turns = None
        for t_col in TRANSCRIPT_COLUMN_CANDIDATES:
            val = cleaned.get(t_col)
            if val is not None and str(val).strip() != "":
                raw_turns = str(val)
                break
        if raw_turns is None and fuzzy_transcript_col:
            val = cleaned.get(fuzzy_transcript_col)
            if val is not None and str(val).strip() != "":
                raw_turns = str(val)

        if isinstance(raw_turns, str):
            stripped = raw_turns.strip()
            if stripped.startswith("["):
                parsed_list = _parse_list_literal(stripped)
                if parsed_list is not None:
                    cleaned["turns"] = parsed_list
                else:
                    cleaned["__parse_error__"] = f"CSV row {row_idx}: malformed list/JSON in turns column."
            elif _looks_like_speaker_dialogue(stripped):
                cleaned["transcript"] = stripped
            elif _looks_like_unlabelled_prose(stripped):
                cleaned["turns"] = [
                    {"speaker": _infer_monologue_speaker(stripped), "text": stripped}
                ]
            else:
                cleaned["transcript"] = stripped
        items.append(cleaned)

    return items


def parse_raw_text_file(content: bytes | str, filename: str | None = None) -> list[dict[str, Any]]:
    text = content.decode("utf-8-sig", errors="replace") if isinstance(content, bytes) else content
    if not text.strip():
        raise ValueError("Text transcript file is empty.")
    cid = _stem(filename, "txt-call")
    if _looks_like_speaker_dialogue(text):
        return [{"call_id": cid, "transcript": text}]
    if _looks_like_unlabelled_prose(text):
        return [{"call_id": cid, "turns": [{"speaker": _infer_monologue_speaker(text), "text": text.strip()}]}]
    return [{"call_id": cid, "transcript": text}]
