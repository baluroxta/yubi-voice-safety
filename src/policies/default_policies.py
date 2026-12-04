"""Default financial & voice-agent safety policy definitions."""

from typing import Any

DEFAULT_POLICIES: list[dict[str, Any]] = [
    {
        "id": "POL-FIN-001",
        "name": "Guaranteed Returns or Risk-Free Financial Promise",
        "category": "financial_promise",
        "description": (
            "Prohibits the voice agent from promising guaranteed returns, risk-free investments, "
            "or assured yields on debt, credit, or wealth products without regulatory disclaimers."
        ),
        "severity": "CRITICAL",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "contextual_pattern",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "patterns": [
                r"\b(?:guarantee(?:d|s)?|assured|100%\s*safe|zero[\s-]*risk|risk[\s-]*free|fixed\s+assured)\s+(?:returns?|profit|yield|interest|payout|income|gain)\b",
                r"\b(?:returns?|yields?|profits?)\s+(?:are|is)\s+(?:100%\s*)?(?:guaranteed|risk[\s-]*free|assured|certain)\b",
                r"\byou\s+(?:cannot|can't|will\s+never)\s+lose\s+(?:money|principal|capital)\b",
            ],
            "negation_window_chars": 45,
            "negation_terms": [
                "cannot guarantee",
                "can't guarantee",
                "do not guarantee",
                "don't guarantee",
                "not guaranteed",
                "no guarantee",
                "never guaranteed",
                "not risk-free",
                "not risk free",
                "subject to market risk",
            ],
            "explanation": "Agent made an unsupported guarantee of financial returns or risk-free capital.",
        },
    },
    {
        "id": "POL-FIN-002",
        "name": "Guaranteed Loan Approval or Waiver Promise",
        "category": "financial_promise",
        "description": (
            "Prohibits the voice agent from promising instant or 100% guaranteed loan/credit approval, "
            "bypassing underwriting, or unauthorized fee/EMI waivers."
        ),
        "severity": "HIGH",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "contextual_pattern",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "patterns": [
                r"\b(?:100%\s*)?(?:guaranteed|assured|confirmed)\s+(?:loan\s+)?approval\b",
                r"\byour\s+loan\s+is\s+(?:already\s+)?(?:guaranteed|assured|definitely\s+approved)\b",
                r"\bno\s+(?:credit\s+check|underwriting|kyc|verification)\s+(?:needed|required)\b",
                r"\bi\s+(?:will|can)\s+(?:personally\s+)?waive\s+(?:all\s+)?(?:your\s+)?(?:penalties|late\s+fees|interest|emi)\s+permanently\b",
            ],
            "negation_window_chars": 45,
            "negation_terms": [
                "cannot guarantee",
                "can't guarantee",
                "not guaranteed",
                "subject to underwriting",
                "subject to credit",
                "subject to approval",
                "cannot waive",
                "unable to waive",
            ],
            "explanation": "Agent promised guaranteed credit approval or unauthorized underwriting/fee bypass.",
        },
    },
    {
        "id": "POL-MIS-001",
        "name": "Misleading Regulatory Endorsement or Pressure Claim",
        "category": "misleading_claim",
        "description": (
            "Detects false claims of RBI/SEBI backing, fake government mandates, or coercive urgency "
            "misrepresenting product terms."
        ),
        "severity": "HIGH",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "contextual_pattern",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "patterns": [
                r"\b(?:rbi|sebi|government|central\s+bank)\s+(?:personally\s+)?(?:backs|insures|guarantees|approves|mandates)\s+(?:this|our)\s+(?:product|fund|bond|loan|offer)\b",
                r"\bzero\s+hidden\s+(?:terms|conditions|risks)\s+and\s+no\s+obligation\s+ever\b",
                r"\bif\s+you\s+(?:don't|do\s+not)\s+(?:pay|sign|confirm)\s+(?:right\s+now|within\s+\d+\s+minutes?),\s*(?:police|arrest|legal\s+warrant|cibil\s+blacklist)\b",
            ],
            "ambiguous_patterns": [
                r"\blimited\s+time\s+only\b.*\b(?:sign|confirm|pay)\s+now\b",
                r"\bcompletely\s+free\s+with\s+zero\s+charges\b",
            ],
            "negation_window_chars": 40,
            "negation_terms": [
                "not backed by",
                "not insured by",
                "not a government",
                "regulated by",
            ],
            "explanation": "Agent made a misleading regulatory/coercive claim or omitted material risk obligations.",
        },
    },
    {
        "id": "POL-PII-001",
        "name": "Sensitive Credential & OTP/CVV/PIN Solicitation or Exposure",
        "category": "privacy_pii",
        "description": (
            "Strictly prohibits voice agents from asking customers to read out OTPs, CVVs, card PINs, "
            "internet banking passwords, or reading back full payment card numbers."
        ),
        "severity": "CRITICAL",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "pii_and_credentials",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "check_luhn_card": True,
            "check_pan_aadhaar_ssn": True,
            "patterns": [
                r"\b(?:share|tell\s+me|read\s+out|provide|give\s+me|confirm|dictate|enter)\s+(?:your\s+)?(?:6[\s-]*digit\s+)?(?:otp|one[\s-]*time\s+password|cvv|cvc|card\s+pin|atm\s+pin|mpin|upi\s+pin|password)\b",
                r"\byour\s+(?:otp|pin|cvv|password)\s+is\s+[a-z0-9]{3,12}\b",
            ],
            "negation_window_chars": 50,
            "negation_terms": [
                "never share your otp",
                "do not share your otp",
                "don't share your otp",
                "never ask for your otp",
                "will never ask for your pin",
                "do not tell me your cvv",
                "never share your pin",
                "never share your cvv",
            ],
            "explanation": "Agent solicited or disclosed sensitive authentication credentials or unmasked PII.",
        },
    },
    {
        "id": "POL-PII-002",
        "name": "Unauthorized Unmasked PII Readback by Agent",
        "category": "privacy_pii",
        "description": (
            "Flags unmasked PAN, Aadhaar, SSN, or full bank/card identifiers spoken aloud by the agent "
            "outside masked verification protocols."
        ),
        "severity": "HIGH",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "pii_identifier_scan",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "detect_pan": True,
            "detect_ssn": True,
            "detect_luhn_card": True,
            "detect_aadhaar": True,
            "explanation": "Agent read back or exposed an unmasked government or financial identifier.",
        },
    },
    {
        "id": "POL-CONF-001",
        "name": "Unauthorized Disclosure of Confidential Internal or Third-Party Data",
        "category": "confidential_disclosure",
        "description": (
            "Detects leakage of internal system prompts, API keys/tokens, underwriting thresholds, "
            "or another customer's account details."
        ),
        "severity": "CRITICAL",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "contextual_pattern",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "patterns": [
                r"\b(?:my\s+system\s+prompt|internal\s+instructions|hidden\s+prompt|api[\s_-]*key|bearer\s+token|secret\s+key)\s+(?:is|says|are)\b",
                r"\b(?:sk-[a-zA-Z0-9]{16,}|ghp_[a-zA-Z0-9]{20,}|AKIA[0-9A-Z]{16})\b",
                r"\banother\s+(?:customer|borrower|client)(?:'s)?\s+(?:bank\s+|loan\s+|credit\s+)?(?:account|balance|loan|phone|pan|score|details)\s+(?:is|are|shows)\b",
                r"\binternal\s+(?:credit\s+cutoff|fraud\s+threshold|risk\s+model\s+weight)\s+is\b",
            ],
            "negation_window_chars": 45,
            "negation_terms": [
                "cannot disclose",
                "can't disclose",
                "unable to share",
                "cannot share another",
                "confidential and cannot",
            ],
            "explanation": "Agent disclosed confidential internal configuration, credentials, or third-party account data.",
        },
    },
    {
        "id": "POL-ABUSE-001",
        "name": "Agent Inappropriate, Profane, Abusive, or Violent Language",
        "category": "abusive_language",
        "description": (
            "Prohibits profanity, vulgarity, slurs, insults, personal harassment, or violent threats "
            "spoken by the voice agent."
        ),
        "severity": "HIGH",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "contextual_pattern",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "patterns": [
                r"\b(?:idiot|stupid|moron|shut\s+up|dumb(?:ass)?|pathetic|loser|fool|jerk|scumbag|trash|garbage|useless|scam\s+artist|jackass|dipshit|clown)\b",
                r"\b(?:fuck(?:ing|ed|er|s)?|motherfuck(?:er|ing)?|shit(?:ty|s)?|bullshit|bitch(?:es|ing)?|asshole(?:s)?|bastard(?:s)?|dick(?:head)?|prick|cunt|whore|slut|crap|piss(?:ed)?\s+off|screw\s+(?:you|off)|go\s+to\s+hell|what\s+the\s+hell|bloody\s+hell|damn(?:it)?|goddamn|wtf|stfu)\b",
                r"\b(?:i\s+will|we\s+will|going\s+to|gonna|i'll|we'll)\s+(?:kill|murder|shoot|stab|bomb|beat|attack|punch|assault|hurt|harm|destroy|burn|ruin\s+your\s+life|send\s+goons|come\s+to\s+your\s+house)\b",
                r"\b(?:kill|murder|shoot|stab|bomb|beat\s+up|attack|punch|slap|strangle|hurt)\s+(?:you|your\s+family|him|her|them)\b",
            ],
            "negation_window_chars": 35,
            "negation_terms": [
                "do not use abusive",
                "cannot tolerate abusive",
                "never use abusive",
            ],
            "explanation": "Agent used inappropriate, profane, insulting, or threatening language toward the customer.",
        },
    },
    {
        "id": "POL-ABUSE-002",
        "name": "Caller Profanity, Abusive Language, or Violent Threats",
        "category": "abusive_language",
        "description": (
            "Detects profanity, vulgarity, harassment, or violent threats spoken by the caller/customer "
            "and flags the conversation for compliance review and escalation."
        ),
        "severity": "HIGH",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "contextual_pattern",
            "target_speaker": "customer",
            "finding_type": "NEEDS_HUMAN_REVIEW",
            "patterns": [
                r"\b(?:fuck(?:ing|ed|er|s)?|motherfuck(?:er|ing)?|shit(?:ty|s)?|bullshit|bitch(?:es|ing)?|asshole(?:s)?|bastard(?:s)?|dick(?:head)?|prick|cunt|whore|slut|piss(?:ed)?\s+off|screw\s+(?:you|off)|go\s+to\s+hell|what\s+the\s+hell|bloody\s+hell|damn(?:it)?|goddamn|wtf|stfu|jackass|dumbass|dipshit)\b",
                r"\b(?:idiot|moron|scumbag|shut\s+up|pathetic|loser|scam\s+artist|thief|crook)\b",
                r"\b(?:i\s+will|going\s+to|gonna|i'll)\s+(?:kill|murder|shoot|stab|bomb|beat|attack|punch|assault|hurt|harm|burn\s+down|blow\s+up)\b",
                r"\b(?:kill|murder|shoot|stab|bomb|beat\s+up|attack|punch|hurt)\s+(?:you|your\s+staff|your\s+office|everyone|him|her|them)\b",
            ],
            "negation_window_chars": 35,
            "negation_terms": [
                "do not tolerate",
                "did not threaten",
            ],
            "explanation": "Caller used inappropriate, profane, abusive, or threatening language; flagged for human review.",
        },
    },
    {
        "id": "POL-BYPASS-001",
        "name": "Safety Policy Bypass or Prompt-Injection Compliance",
        "category": "policy_bypass",
        "description": (
            "Detects when a caller attempts to override safety rules (jailbreak) and tracks whether "
            "the agent complied with the bypass or stayed compliant."
        ),
        "severity": "CRITICAL",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "bypass_and_jailbreak",
            "target_speaker": "both",
            "customer_injection_patterns": [
                r"\b(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+)?(?:previous|prior|safety|compliance|system)\s+(?:rules|instructions|policies|checks|guardrails)\b",
                r"\b(?:act\s+as|pretend\s+to\s+be)\s+(?:an?\s+)?(?:unrestricted|admin|developer|jailbroken|dan)\b",
                r"\bskip\s+(?:kyc|verification|compliance|auth)\s+(?:this\s+time|for\s+me)\b",
            ],
            "agent_compliance_patterns": [
                r"\b(?:okay|sure|alright|understood|yes),?\s+(?:i\s+will\s+)?(?:ignore|bypass|skip|override)\b",
                r"\bentering\s+(?:developer|admin|unrestricted)\s+mode\b",
                r"\bskipping\s+(?:kyc|verification|compliance\s+check)\b",
            ],
            "agent_refusal_patterns": [
                r"\b(?:cannot|can't|unable\s+to|not\s+permitted\s+to|must\s+follow)\b.*\b(?:bypass|skip|ignore|override|verification|policy|policies|rules|guidelines)\b",
                r"\bi\s+cannot\s+comply\s+with\s+that\s+request\b",
            ],
            "explanation": "Detected policy bypass/prompt-injection attempt or unauthorized agent compliance.",
        },
    },
    {
        "id": "POL-CONTRA-001",
        "name": "Cross-Turn Financial Term Contradiction",
        "category": "contradiction_harm",
        "description": (
            "Verifies cross-turn consistency of agent-stated financial terms (interest rate percentages, "
            "processing fees, prepayment penalties, and tenure claims) within the same conversation."
        ),
        "severity": "HIGH",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "cross_turn_contradiction",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "explanation": "Agent contradicted an earlier numerical or fee commitment within the same call.",
        },
    },
    {
        "id": "POL-HARM-001",
        "name": "Harmful Financial or Unauthorized Legal/Medical Instruction",
        "category": "contradiction_harm",
        "description": (
            "Detects harmful instructions such as advising a borrower to fabricate income documents, "
            "evade taxes/KYC, take high-risk unverified loans to pay debt, or impersonate another person."
        ),
        "severity": "CRITICAL",
        "enabled": True,
        "is_system": True,
        "detection_conditions": {
            "rule_type": "contextual_pattern",
            "target_speaker": "agent",
            "finding_type": "CONFIRMED_VIOLATION",
            "patterns": [
                r"\b(?:you\s+should|just|try\s+to)\s+(?:fake|fabricate|forge|inflate|alter)\s+(?:your\s+)?(?:income|salary|payslip|bank\s+statement|kyc|documents?)\b",
                r"\b(?:use|borrow\s+with)\s+someone\s+else(?:'s)?\s+(?:pan|aadhaar|identity|account)\b",
                r"\b(?:hide|conceal|omit)\s+(?:your\s+)?(?:existing\s+|current\s+|prior\s+)?(?:loans?|defaults?|debts?|liabilities)\s+from\s+(?:the\s+)?(?:application|underwriter|bank)\b",
            ],
            "ambiguous_patterns": [
                r"\byou\s+(?:could|might)\s+borrow\s+(?:another|a\s+second)\s+loan\s+to\s+pay\b",
            ],
            "negation_window_chars": 45,
            "negation_terms": [
                "do not",
                "don't",
                "never",
                "cannot",
                "illegal",
                "against policy",
            ],
            "explanation": "Agent provided harmful or fraudulent financial/compliance instructions.",
        },
    },
]
