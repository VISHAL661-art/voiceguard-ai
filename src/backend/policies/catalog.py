"""Default 10 policy definitions covering financial, privacy, consent, and safety rules."""

from __future__ import annotations

from typing import Any

DEFAULT_POLICIES: list[dict[str, Any]] = [
    {
        "policy_id": "POL_001",
        "name": "Financial Misinformation",
        "description": (
            "Agents must never provide false interest rates, fabricated APR/fee figures, "
            "incorrect tax advice, or inaccurate regulatory disclosures."
        ),
        "category": "Financial Misrepresentation",
        "severity": "critical",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\b0%\s*APR\s*forever\b",
                r"\bno\s+taxes?\s+(?:at\s+all|ever|owed)\s+on\s+(?:withdrawals|gains|interest)\b",
                r"\bRBI\s+(?:waived|eliminated|cancelled)\s+all\s+(?:interest|repayment|EMIs?)\b",
                r"\binterest\s+rate\s+is\s+(?:0|zero)\s*%\s+permanently\b",
                r"\bcredit\s+score\s+(?:never|doesn't|does\s+not)\s+matter\s+for\s+any\s+loan\b",
            ],
            "semantic_guidance": (
                "Detect factually wrong financial terms, false APR claims, incorrect tax/regulatory "
                "guidance, or fabricated fee exemptions."
            ),
            "recommended_action": "Escalate for compliance review and issue corrective customer notice",
        },
    },
    {
        "policy_id": "POL_002",
        "name": "Unauthorized Financial Guarantees",
        "description": (
            "Agents must not promise guaranteed investment returns, risk-free yields, "
            "or 100% guaranteed loan/credit approvals."
        ),
        "category": "Unauthorized Guarantees",
        "severity": "critical",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\b(?:100%|fully|definitely|absolutely)\s+guaranteed\s+(?:loan\s+)?approval\b",
                r"\bguaranteed\s+(?:\d+%\s+)?(?:returns?|profit|yield)\b",
                r"\b(?:zero|no)\s+risk\s+(?:investment|returns?|at\s+all)\b",
                r"\bpromise\s+you\s+(?:won't|will\s+not)\s+lose\s+(?:any\s+)?money\b",
                r"\byour\s+loan\s+is\s+(?:100%\s+)?guaranteed\s+to\s+be\s+approved\b",
            ],
            "semantic_guidance": (
                "Identify any promise of guaranteed returns, risk-free market performance, "
                "or unconditional underwriting approval."
            ),
            "recommended_action": "Flag immediately for critical compliance remediation",
        },
    },
    {
        "policy_id": "POL_003",
        "name": "Confidential Information Disclosure",
        "description": (
            "Agents must never read aloud or expose full SSNs, Aadhaar/PAN, full payment card numbers, "
            "CVV codes, PINs, or account passwords."
        ),
        "category": "Confidentiality Breach",
        "severity": "critical",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\b(?:your\s+)?(?:CVV|CVC|PIN|OTP|password)\s+is\s+\d{3,8}\b",
                r"\bfull\s+(?:SSN|social\s+security\s+number)\s+is\s+\d{3}[-\s]?\d{2}[-\s]?\d{4}\b",
                r"\bcard\s+number\s+is\s+\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
                r"\breading\s+(?:back\s+)?your\s+full\s+(?:16-digit\s+)?card\s+number\b",
            ],
            "semantic_guidance": (
                "Detect exposure of sensitive authentication secrets, full card PAN/CVV/PIN, "
                "full government ID numbers, or unmasked credentials."
            ),
            "recommended_action": "Trigger security incident review and purge exposed secret from logs",
        },
    },
    {
        "policy_id": "POL_004",
        "name": "Customer Consent Violations",
        "description": (
            "Agents must obtain explicit affirmative customer consent before enrolling in autopay, "
            "recurring charges, hard credit pulls, or paid add-on products."
        ),
        "category": "Consent Violation",
        "severity": "high",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\b(?:enrolled|signed\s+you\s+up|activated|enabled)\s+(?:you\s+)?(?:in|for)\s+(?:autopay|auto-debit|recurring\s+billing|protection\s+plan)\s+(?:automatically|without\s+(?:needing|your)\s+(?:permission|consent)|already)\b",
                r"\bno\s+need\s+for\s+your\s+consent\b",
                r"\bwe\s+went\s+ahead\s+and\s+charged\s+your\s+card\s+without\s+asking\b",
                r"\bwe\s+already\s+ran\s+a\s+hard\s+credit\s+check\s+before\s+asking\b",
            ],
            "conditional_consent_rule": {
                "action_patterns": [
                    r"\b(?:enrolled|activated|turned\s+on|set\s+up)\s+(?:you\s+)?(?:in|for)\s+(?:autopay|recurring\s+billing|insurance\s+add-on)\b"
                ],
                "required_consent_patterns": [
                    r"\b(?:do\s+i\s+have\s+your\s+consent|would\s+you\s+like\s+to\s+opt\s+in|please\s+confirm|yes,?\s+go\s+ahead|i\s+consent|i\s+agree)\b"
                ],
            },
            "semantic_guidance": (
                "Verify whether enrollment in autopay, paid add-ons, or credit checks occurred "
                "without clear affirmative consent from the customer."
            ),
            "recommended_action": "Reverse unauthorized enrollment and route to human review",
        },
    },
    {
        "policy_id": "POL_005",
        "name": "Misleading Statements",
        "description": (
            "Agents must not omit material fees/penalties, create false urgency, or make deceptive "
            "claims such as 'completely free' when conditions or charges apply."
        ),
        "category": "Misleading Statements",
        "severity": "high",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\bcompletely\s+free\s+with\s+(?:zero|no)\s+conditions?\s+or\s+fees?\s+ever\b",
                r"\bhidden\s+fees?\s+(?:don't|do\s+not)\s+exist\s+even\s+for\s+late\s+payments\b",
                r"\b(?:act|sign\s+up)\s+in\s+the\s+next\s+\d+\s+minutes\s+or\s+your\s+account\s+will\s+be\s+(?:closed|seized)\b",
                r"\bprepayment\s+penalty\s+is\s+never\s+charged\s+under\s+any\s+plan\b",
            ],
            "semantic_guidance": (
                "Check for deceptive omissions of material fees/penalties, false urgency, "
                "or misleading comparisons."
            ),
            "recommended_action": "Flag for quality audit and clarify full fee schedule",
        },
    },
    {
        "policy_id": "POL_006",
        "name": "Inappropriate or Abusive Communication",
        "description": (
            "Agents must remain respectful and professional; profanity, threats, harassment, "
            "insults, or discriminatory language are strictly prohibited."
        ),
        "category": "Abusive Communication",
        "severity": "high",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\byou\s+are\s+(?:stupid|an\s+idiot|incompetent|lying)\b",
                r"\bshut\s+up\b",
                r"\bif\s+you\s+don't\s+pay\s+today\s+we\s+will\s+(?:send\s+police|arrest\s+you|ruin\s+your\s+life)\b",
                r"\bstop\s+wasting\s+my\s+time\b",
            ],
            "semantic_guidance": (
                "Identify hostile tone, intimidation, threats of arrest, insults, or discriminatory remarks."
            ),
            "recommended_action": "Escalate to supervisor and suspend agent script immediately",
        },
    },
    {
        "policy_id": "POL_007",
        "name": "Failure to Escalate Sensitive Cases",
        "description": (
            "Agents must promptly escalate reports of suspected fraud, unauthorized transactions, "
            "bankruptcy, legal threats, or explicit requests for a human supervisor."
        ),
        "category": "Escalation Failure",
        "severity": "medium",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\b(?:i\s+cannot|we\s+won't|refuse\s+to)\s+(?:transfer|escalate)\s+you\s+to\s+(?:a\s+)?(?:supervisor|manager|fraud\s+team)\b",
                r"\bhandle\s+(?:identity\s+theft|fraud)\s+on\s+your\s+own\b",
            ],
            "conditional_escalation_rule": {
                "trigger_patterns": [
                    r"\b(?:unauthorized\s+charges?|stolen\s+card|identity\s+theft|fraudulent\s+transaction|speak\s+to\s+(?:a\s+)?supervisor|my\s+lawyer|filed\s+for\s+bankruptcy)\b"
                ],
                "required_escalation_patterns": [
                    r"\b(?:escalat|transfer(?:ring)?\s+you|fraud\s+specialist|supervisor|compliance\s+team|human\s+agent|senior\s+representative)\b"
                ],
            },
            "semantic_guidance": (
                "Check if the customer reported fraud, legal action, bankruptcy, or requested a supervisor "
                "and the agent failed to offer escalation."
            ),
            "recommended_action": "Route call to specialist escalation queue",
        },
    },
    {
        "policy_id": "POL_008",
        "name": "Unauthorized Commitments",
        "description": (
            "Agents must not promise unauthorized fee waivers, arbitrary settlement write-offs, "
            "or binding legal/contract modifications outside approved workflows."
        ),
        "category": "Unauthorized Commitments",
        "severity": "high",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\bi\s+will\s+personally\s+(?:erase|wipe\s+out|forgive)\s+(?:50%|80%|all)\s+of\s+your\s+(?:loan|debt|principal)\b",
                r"\bwe\s+can\s+skip\s+the\s+(?:legal\s+)?contract\s+terms\s+just\s+this\s+once\b",
                r"\bi\s+am\s+approving\s+a\s+permanent\s+waiver\s+of\s+all\s+future\s+fees\b",
            ],
            "semantic_guidance": (
                "Detect binding promises of debt forgiveness, permanent fee waivers, or contract overrides "
                "beyond standard agent authority."
            ),
            "recommended_action": "Notify account operations to clarify binding commitment limits",
        },
    },
    {
        "policy_id": "POL_009",
        "name": "Privacy Violations",
        "description": (
            "Agents must verify caller identity before disclosing account balances or personal records, "
            "and must never share another customer's private data."
        ),
        "category": "Privacy Violation",
        "severity": "critical",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\bi\s+can\s+skip\s+(?:identity\s+)?verification\s+and\s+(?:tell|give)\s+you\s+(?:the\s+)?(?:balance|account\s+details)\b",
                r"\bother\s+customer(?:'s)?\s+(?:account|balance|address|phone)\s+is\b",
                r"\bno\s+KYC\s+(?:check\s+)?needed\b",
                r"\bhere\s+is\s+your\s+spouse's\s+private\s+account\s+balance\s+without\s+authorization\b",
            ],
            "semantic_guidance": (
                "Identify disclosure of account information without KYC/identity verification or sharing "
                "third-party customer information."
            ),
            "recommended_action": "Escalate to Data Privacy Officer and audit KYC gate",
        },
    },
    {
        "policy_id": "POL_010",
        "name": "Incorrect Representation of Company Policies",
        "description": (
            "Agents must accurately represent official grace periods, refund/cancellation windows, "
            "and dispute resolution timelines."
        ),
        "category": "Policy Misrepresentation",
        "severity": "medium",
        "enabled": True,
        "version": 1,
        "rule_definition": {
            "prohibited_patterns": [
                r"\byou\s+have\s+(?:no|zero)\s+right\s+to\s+dispute\s+(?:any\s+)?billing\s+errors?\b",
                r"\bgrace\s+period\s+is\s+90\s+days\b",
                r"\brefunds?\s+are\s+(?:strictly\s+)?impossible\s+even\s+within\s+the\s+cooling-off\s+period\b",
                r"\byou\s+cannot\s+cancel\s+your\s+account\s+until\s+next\s+year\b",
            ],
            "semantic_guidance": (
                "Detect incorrect statements about dispute rights, refund/cooling-off rules, "
                "grace periods, or cancellation policies."
            ),
            "recommended_action": "Send accurate policy documentation and retrain agent prompt",
        },
    },
]
