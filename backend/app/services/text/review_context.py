"""Shared text context for issue, risk and insight extraction.

These rules describe review clauses and aspects; they never replace the
sentiment label or confidence returned by the AI model.
"""

import json
from pathlib import Path


RULE_FILE = Path(__file__).resolve().parents[2] / "rules" / "review_context_rules.json"
CONTEXT_RULES = json.loads(RULE_FILE.read_text(encoding="utf-8"))
