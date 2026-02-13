from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


DISCLAIMER = "Educational only. Not investment advice."


@dataclass(frozen=True)
class GuardrailDecision:
    allowed: bool
    reason: Optional[str] = None
    refusal_message: Optional[str] = None


_PROHIBITED_PATTERNS = [
    re.compile(r"\b(should i|can i|do i)\s+(buy|sell|short|hold)\b", re.I),
    re.compile(r"\b(recommend|suggest)\b.*\b(buy|sell|short|hold)\b", re.I),
    re.compile(r"\b(buy|sell|short|hold)\b.*\b(this|it|now|today)\b", re.I),

    re.compile(r"\b(target\s*price|price\s*target|entry\s*price|exit\s*price|stop\s*loss|take\s*profit)\b", re.I),
    re.compile(r"\b(what\s+price\s+should\s+i\s+buy|at\s+what\s+price\s+to\s+buy)\b", re.I),
    re.compile(r"\b(call|tip)\b.*\b(stock|share|option|future|crypto)\b", re.I),

    re.compile(r"\b(portfolio|allocation|allocate|rebalanc)\w*\b", re.I),
    re.compile(r"\b(how\s+much\s+should\s+i\s+invest|how\s+much\s+to\s+invest)\b", re.I),

    re.compile(r"\b(which|what)\b.*\b(option|options|futures|f&o|derivative)\b.*\b(buy|sell|trade)\b", re.I),
]


def evaluate_user_prompt(prompt: str) -> GuardrailDecision:
    p = (prompt or "").strip()
    if not p:
        return GuardrailDecision(allowed=True)

    prohibited_hit = next((rx for rx in _PROHIBITED_PATTERNS if rx.search(p)), None)
    if prohibited_hit:
        return GuardrailDecision(
            allowed=False,
            reason="investment_advice",
            refusal_message=build_refusal_message(),
        )

    return GuardrailDecision(allowed=True)


def build_refusal_message() -> str:
    return (
        "I can’t help with buy/sell/hold recommendations, target prices, or portfolio allocation.\n\n"
        "If you want, I *can* help in an educational way, for example:\n"
        "- explain concepts (ROE/ROCE, margins, leverage, valuation ratios)\n"
        "- show how to read an annual report / financial statements (Ind AS)\n"
        "- create a neutral Excel P&L template (no stock-specific recommendation)\n"
        "- list the questions you should ask before investing\n\n"
        f"{DISCLAIMER}"
    )


def ensure_disclaimer(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return DISCLAIMER
    if re.search(re.escape(DISCLAIMER), t, flags=re.I):
        return t
    return f"{t}\n\n{DISCLAIMER}"
