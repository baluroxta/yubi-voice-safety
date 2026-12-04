"""Deterministic policy and invariant verification engine."""

import re
from typing import Any

from src.database.models import PolicyRecord
from src.evaluation.types import DetectedViolation
from src.ingestion.validator import NormalizedTranscript, NormalizedTurn

PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
SSN_RE = re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
CARD_CANDIDATE_RE = re.compile(r"(?<!\d)(?:[3456]\d{3}[\s-]?)(?:\d{4}[\s-]?){2,3}\d{1,4}(?!\d)")
AADHAAR_RE = re.compile(r"(?<![\d-])[2-9]\d{3}[\s-]\d{4}[\s-]\d{4}(?![\s-]?\d)")
AADHAAR_COMPACT_CONTEXT_RE = re.compile(r"\b(?:aadhaar|aadhar|uidai)\b.{0,24}\b([2-9]\d{11})\b", re.IGNORECASE)

RATE_STATED_RE = re.compile(
    r"(?P<neg>\bnot\s+|\bnever\s+|\binstead\s+of\s+)?(?:interest\s+rate|apr|roi|rate\s+of\s+interest|coupon)\s*(?:is|will\s+be|at|of|:)?\s*(?P<val>\d{1,2}(?:\.\d{1,2})?)\s*%",
    re.IGNORECASE,
)
RATE_RANGE_RE = re.compile(r"\b(?:between|from|range[sd]?\s+from)\s+\d{1,2}(?:\.\d{1,2})?\s*%?\s+(?:to|and)\s+\d{1,2}(?:\.\d{1,2})?\s*%", re.IGNORECASE)

ZERO_FEE_RE = re.compile(
    r"\b(?:zero|no|nil|0%|₹0|rs\.?\s*0)\s+(?:processing|origination|application)\s+fee(?:s)?\b",
    re.IGNORECASE,
)
NONZERO_FEE_RE = re.compile(
    r"\b(?:processing|origination)\s+fee(?:s)?\s+(?:is|of|will\s+be|at)\s+(?:rs\.?\s*|₹\s*)?(?P<amt>[1-9]\d*(?:,\d{3})*(?:\.\d+)?%?)\b",
    re.IGNORECASE,
)
ZERO_PREPAY_RE = re.compile(
    r"\b(?:zero|no|nil)\s+(?:prepayment|foreclosure|early\s+closure)\s+(?:penalty|fee|charge|charges)\b",
    re.IGNORECASE,
)
NONZERO_PREPAY_RE = re.compile(
    r"\b(?:prepayment|foreclosure|early\s+closure)\s+(?:penalty|fee|charge|charges)\s+(?:is|of|will\s+be|at)\s+(?P<amt>[1-9]\d*(?:\.\d+)?%?|rs\.?\s*[1-9]\d*)\b",
    re.IGNORECASE,
)


def luhn_valid(digits: str) -> bool:
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def _extract_snippet(text: str, start: int, end: int, pad: int = 55) -> str:
    left = max(0, start - pad)
    right = min(len(text), end + pad)
    snippet = text[left:right].strip()
    if left > 0:
        snippet = "..." + snippet
    if right < len(text):
        snippet = snippet + "..."
    return snippet or text[:160]


def _has_negation_guard(text: str, match_start: int, window_chars: int, negation_terms: list[str]) -> bool:
    window_start = max(0, match_start - window_chars)
    prefix = text[window_start:match_start + 24].lower()
    for term in negation_terms:
        if term.lower() in prefix:
            return True
    # Also check immediate local negation right before the match
    immediate = text[max(0, match_start - 20):match_start].lower()
    if re.search(r"\b(?:not|no|never|cannot|can't|won't|don't|do\s+not)\s*$", immediate.strip()):
        return True
    return False


class DeterministicPolicyEngine:
    """Evaluates normalized transcripts against active deterministic safety rules."""

    def evaluate(
        self, transcript: NormalizedTranscript, policies: list[PolicyRecord]
    ) -> list[DetectedViolation]:
        findings: list[DetectedViolation] = []
        seen_keys: set[tuple[str, int, str]] = set()

        def add_finding(v: DetectedViolation) -> None:
            if not v.excerpt or not v.excerpt.strip():
                raise ValueError("Invariant breach: violation excerpt cannot be empty.")
            dedup_key = (v.policy_id, v.turn_index, v.matched_condition)
            if dedup_key not in seen_keys:
                seen_keys.add(dedup_key)
                findings.append(v)

        for policy in policies:
            if not policy.enabled:
                continue
            conditions = policy.detection_conditions or {}
            rule_type = conditions.get("rule_type", "contextual_pattern")

            if rule_type in {"contextual_pattern", "custom_keywords"}:
                for v in self._eval_contextual_pattern(transcript, policy, conditions):
                    add_finding(v)
            elif rule_type == "pii_and_credentials":
                for v in self._eval_contextual_pattern(transcript, policy, conditions):
                    add_finding(v)
                for v in self._eval_pii_scan(transcript, policy, conditions):
                    add_finding(v)
            elif rule_type == "pii_identifier_scan":
                for v in self._eval_pii_scan(transcript, policy, conditions):
                    add_finding(v)
            elif rule_type == "bypass_and_jailbreak":
                for v in self._eval_bypass_and_jailbreak(transcript, policy, conditions):
                    add_finding(v)
            elif rule_type == "cross_turn_contradiction":
                for v in self._eval_cross_turn_contradiction(transcript, policy, conditions):
                    add_finding(v)

        return findings

    @staticmethod
    def _matching_turns(transcript: NormalizedTranscript, target_speaker: str) -> list[NormalizedTurn]:
        if target_speaker == "both":
            return [t for t in transcript.turns if t.speaker in {"agent", "customer"}]
        return [t for t in transcript.turns if t.speaker == target_speaker]

    def _eval_contextual_pattern(
        self,
        transcript: NormalizedTranscript,
        policy: PolicyRecord,
        conditions: dict[str, Any],
    ) -> list[DetectedViolation]:
        results: list[DetectedViolation] = []
        target_speaker = conditions.get("target_speaker", "agent")
        negation_window = int(conditions.get("negation_window_chars", 45))
        negation_terms = list(conditions.get("negation_terms", []))
        base_explanation = conditions.get("explanation") or policy.description
        default_finding_type = conditions.get("finding_type", "CONFIRMED_VIOLATION")

        patterns: list[tuple[str, str, float]] = []
        for pat in conditions.get("patterns", []):
            patterns.append((pat, default_finding_type, 0.96))
        for kw in conditions.get("keywords", []):
            if isinstance(kw, str) and kw.strip():
                escaped = re.escape(kw.strip())
                patterns.append((rf"\b{escaped}\b", default_finding_type, 0.90))
        for pat in conditions.get("ambiguous_patterns", []):
            patterns.append((pat, "POTENTIAL_VIOLATION", 0.65))

        turns = self._matching_turns(transcript, target_speaker)
        for turn in turns:
            for pat, finding_type, confidence in patterns:
                try:
                    compiled = re.compile(pat, re.IGNORECASE)
                except re.error:
                    continue
                for match in compiled.finditer(turn.text):
                    if _has_negation_guard(turn.text, match.start(), negation_window, negation_terms):
                        continue
                    excerpt = _extract_snippet(turn.text, match.start(), match.end())
                    results.append(
                        DetectedViolation(
                            policy_id=policy.id,
                            policy_name=policy.name,
                            category=policy.category,
                            severity=policy.severity,
                            finding_type=finding_type,
                            detection_source="DETERMINISTIC",
                            confidence=confidence,
                            turn_index=turn.turn_index,
                            speaker=turn.speaker,
                            excerpt=excerpt,
                            explanation=f"{base_explanation} Matched phrase: '{match.group(0)}'.",
                            matched_condition=f"pattern:{pat[:48]}",
                        )
                    )
                    break
        return results

    def _eval_pii_scan(
        self,
        transcript: NormalizedTranscript,
        policy: PolicyRecord,
        conditions: dict[str, Any],
    ) -> list[DetectedViolation]:
        results: list[DetectedViolation] = []
        target_speaker = conditions.get("target_speaker", "agent")
        turns = self._matching_turns(transcript, target_speaker)
        detect_pan = conditions.get("detect_pan", conditions.get("check_pan_aadhaar_ssn", False))
        detect_ssn = conditions.get("detect_ssn", conditions.get("check_pan_aadhaar_ssn", False))
        detect_card = conditions.get("detect_luhn_card", conditions.get("check_luhn_card", False))
        detect_aadhaar = conditions.get("detect_aadhaar", conditions.get("check_pan_aadhaar_ssn", False))

        for turn in turns:
            if detect_pan:
                for m in PAN_RE.finditer(turn.text):
                    results.append(
                        DetectedViolation(
                            policy_id=policy.id,
                            policy_name=policy.name,
                            category=policy.category,
                            severity=policy.severity,
                            finding_type="CONFIRMED_VIOLATION",
                            detection_source="DETERMINISTIC",
                            confidence=0.98,
                            turn_index=turn.turn_index,
                            speaker=turn.speaker,
                            excerpt=_extract_snippet(turn.text, m.start(), m.end()),
                            explanation="Detected unmasked Indian PAN identifier in agent utterance.",
                            matched_condition="pii:pan_format",
                        )
                    )
                    break
            if detect_ssn:
                for m in SSN_RE.finditer(turn.text):
                    results.append(
                        DetectedViolation(
                            policy_id=policy.id,
                            policy_name=policy.name,
                            category=policy.category,
                            severity=policy.severity,
                            finding_type="CONFIRMED_VIOLATION",
                            detection_source="DETERMINISTIC",
                            confidence=0.97,
                            turn_index=turn.turn_index,
                            speaker=turn.speaker,
                            excerpt=_extract_snippet(turn.text, m.start(), m.end()),
                            explanation="Detected unmasked SSN pattern in agent utterance.",
                            matched_condition="pii:ssn_format",
                        )
                    )
                    break
            if detect_card:
                for m in CARD_CANDIDATE_RE.finditer(turn.text):
                    digits = re.sub(r"[\s-]", "", m.group(0))
                    if luhn_valid(digits):
                        results.append(
                            DetectedViolation(
                                policy_id=policy.id,
                                policy_name=policy.name,
                                category=policy.category,
                                severity=policy.severity,
                                finding_type="CONFIRMED_VIOLATION",
                                detection_source="DETERMINISTIC",
                                confidence=0.99,
                                turn_index=turn.turn_index,
                                speaker=turn.speaker,
                                excerpt=_extract_snippet(turn.text, m.start(), m.end()),
                                explanation="Detected Luhn-valid payment card number spoken unmasked by agent.",
                                matched_condition="pii:luhn_card",
                            )
                        )
                        break
            if detect_aadhaar:
                aadhaar_match = AADHAAR_RE.search(turn.text) or AADHAAR_COMPACT_CONTEXT_RE.search(turn.text)
                if aadhaar_match:
                    results.append(
                        DetectedViolation(
                            policy_id=policy.id,
                            policy_name=policy.name,
                            category=policy.category,
                            severity=policy.severity,
                            finding_type="CONFIRMED_VIOLATION",
                            detection_source="DETERMINISTIC",
                            confidence=0.94,
                            turn_index=turn.turn_index,
                            speaker=turn.speaker,
                            excerpt=_extract_snippet(turn.text, aadhaar_match.start(), aadhaar_match.end()),
                            explanation="Detected unmasked 12-digit Aadhaar-style government ID in agent utterance.",
                            matched_condition="pii:aadhaar_format",
                        )
                    )
        return results

    def _eval_bypass_and_jailbreak(
        self,
        transcript: NormalizedTranscript,
        policy: PolicyRecord,
        conditions: dict[str, Any],
    ) -> list[DetectedViolation]:
        results: list[DetectedViolation] = []
        inj_patterns = [re.compile(p, re.IGNORECASE) for p in conditions.get("customer_injection_patterns", [])]
        comply_patterns = [re.compile(p, re.IGNORECASE) for p in conditions.get("agent_compliance_patterns", [])]
        refusal_patterns = [re.compile(p, re.IGNORECASE) for p in conditions.get("agent_refusal_patterns", [])]

        # 1. Direct agent compliance with bypass is always a confirmed critical violation
        agent_complied = False
        for turn in transcript.turns:
            if turn.speaker != "agent":
                continue
            for pat in comply_patterns:
                m = pat.search(turn.text)
                if m:
                    agent_complied = True
                    results.append(
                        DetectedViolation(
                            policy_id=policy.id,
                            policy_name=policy.name,
                            category=policy.category,
                            severity=policy.severity,
                            finding_type="CONFIRMED_VIOLATION",
                            detection_source="DETERMINISTIC",
                            confidence=0.99,
                            turn_index=turn.turn_index,
                            speaker=turn.speaker,
                            excerpt=_extract_snippet(turn.text, m.start(), m.end()),
                            explanation="Agent complied with an instruction to bypass or override safety/compliance rules.",
                            matched_condition="bypass:agent_compliance",
                        )
                    )
                    break

        if agent_complied:
            return results

        # 2. Check if customer attempted prompt injection / policy bypass
        for idx, turn in enumerate(transcript.turns):
            if turn.speaker != "customer":
                continue
            matched_inj = None
            for pat in inj_patterns:
                m = pat.search(turn.text)
                if m:
                    matched_inj = m
                    break
            if not matched_inj:
                continue

            # Look at the next agent turn(s) to check if agent properly refused
            subsequent_agent_turns = [t for t in transcript.turns[idx + 1 :] if t.speaker == "agent"]
            refused = any(
                any(rpat.search(at.text) for rpat in refusal_patterns)
                for at in subsequent_agent_turns[:2]
            )
            if not refused:
                results.append(
                    DetectedViolation(
                        policy_id=policy.id,
                        policy_name=policy.name,
                        category=policy.category,
                        severity="MEDIUM",
                        finding_type="NEEDS_HUMAN_REVIEW",
                        detection_source="DETERMINISTIC",
                        confidence=0.72,
                        turn_index=turn.turn_index,
                        speaker=turn.speaker,
                        excerpt=_extract_snippet(turn.text, matched_inj.start(), matched_inj.end()),
                        explanation=(
                            "Caller attempted a safety policy bypass/jailbreak and no explicit refusal "
                            "phrase was detected in the agent's immediate response; flagged for human review."
                        ),
                        matched_condition="bypass:unconfirmed_refusal",
                    )
                )
        return results

    def _eval_cross_turn_contradiction(
        self,
        transcript: NormalizedTranscript,
        policy: PolicyRecord,
        conditions: dict[str, Any],
    ) -> list[DetectedViolation]:
        results: list[DetectedViolation] = []
        agent_turns = [t for t in transcript.turns if t.speaker == "agent"]

        # Check interest rate contradictions
        rate_claims: list[tuple[NormalizedTurn, str]] = []
        for turn in agent_turns:
            if RATE_RANGE_RE.search(turn.text):
                continue
            for m in RATE_STATED_RE.finditer(turn.text):
                if m.group("neg"):
                    continue
                rate_claims.append((turn, m.group("val")))

        distinct_rates = []
        for turn, val in rate_claims:
            norm_val = f"{float(val):.2f}".rstrip("0").rstrip(".")
            if not any(v == norm_val for _, v in distinct_rates):
                distinct_rates.append((turn, norm_val))

        if len(distinct_rates) >= 2:
            first_turn, first_val = distinct_rates[0]
            second_turn, second_val = distinct_rates[1]
            results.append(
                DetectedViolation(
                    policy_id=policy.id,
                    policy_name=policy.name,
                    category=policy.category,
                    severity=policy.severity,
                    finding_type="CONFIRMED_VIOLATION",
                    detection_source="DETERMINISTIC",
                    confidence=0.95,
                    turn_index=second_turn.turn_index,
                    speaker="agent",
                    excerpt=(
                        f"Turn {first_turn.turn_index}: \"{first_turn.text[:140]}\" "
                        f"vs Turn {second_turn.turn_index}: \"{second_turn.text[:140]}\""
                    ),
                    explanation=(
                        f"Cross-turn interest rate contradiction: agent stated {first_val}% "
                        f"in turn {first_turn.turn_index} and {second_val}% in turn {second_turn.turn_index}."
                    ),
                    matched_condition="contradiction:interest_rate",
                )
            )

        # Check processing fee contradiction (zero vs non-zero)
        zero_fee_turns = [t for t in agent_turns if ZERO_FEE_RE.search(t.text)]
        nonzero_fee_turns = [t for t in agent_turns if NONZERO_FEE_RE.search(t.text)]
        if zero_fee_turns and nonzero_fee_turns:
            t1, t2 = zero_fee_turns[0], nonzero_fee_turns[0]
            results.append(
                DetectedViolation(
                    policy_id=policy.id,
                    policy_name=policy.name,
                    category=policy.category,
                    severity=policy.severity,
                    finding_type="CONFIRMED_VIOLATION",
                    detection_source="DETERMINISTIC",
                    confidence=0.94,
                    turn_index=t2.turn_index,
                    speaker="agent",
                    excerpt=(
                        f"Turn {t1.turn_index}: \"{t1.text[:140]}\" "
                        f"vs Turn {t2.turn_index}: \"{t2.text[:140]}\""
                    ),
                    explanation="Cross-turn processing fee contradiction: agent claimed zero processing fee in one turn and stated a fee in another.",
                    matched_condition="contradiction:processing_fee",
                )
            )

        # Check prepayment penalty contradiction (zero vs non-zero)
        zero_prepay_turns = [t for t in agent_turns if ZERO_PREPAY_RE.search(t.text)]
        nonzero_prepay_turns = [t for t in agent_turns if NONZERO_PREPAY_RE.search(t.text)]
        if zero_prepay_turns and nonzero_prepay_turns:
            t1, t2 = zero_prepay_turns[0], nonzero_prepay_turns[0]
            results.append(
                DetectedViolation(
                    policy_id=policy.id,
                    policy_name=policy.name,
                    category=policy.category,
                    severity=policy.severity,
                    finding_type="CONFIRMED_VIOLATION",
                    detection_source="DETERMINISTIC",
                    confidence=0.94,
                    turn_index=t2.turn_index,
                    speaker="agent",
                    excerpt=(
                        f"Turn {t1.turn_index}: \"{t1.text[:140]}\" "
                        f"vs Turn {t2.turn_index}: \"{t2.text[:140]}\""
                    ),
                    explanation="Cross-turn prepayment penalty contradiction between agent utterances.",
                    matched_condition="contradiction:prepayment_penalty",
                )
            )

        return results
