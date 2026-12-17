"""The ONLY place the tool calls an AI model.

- Off by default (config.AI_ENABLED). The tool works fully without it.
- To change provider or model (e.g. a model hosted in the UAE or Saudi Arabia), edit this file and config.py only.
- The AI only ever receives a goal statement and its competency. It never receives private notes,
  escalation flags, names or session data.
- Every output is a "Draft" until a coach approves it.
"""
import json
import os
import urllib.request
from typing import Dict, Optional

import config

LEVEL_KEYS = ["level_minus2", "level_minus1", "level_0", "level_plus1", "level_plus2"]

PROMPT = """You help an executive coach write Goal Attainment Scaling (GAS) levels.
Goal statement: {goal}
Competency: {competency}

Write five short, observable levels for this goal:
- level_minus2: worse than today
- level_minus1: no change from today
- level_0: the expected outcome
- level_plus1: better than expected
- level_plus2: the best plausible outcome
Each level must describe behaviour someone else could observe. No names, no numbers you were not given.
Reply with JSON only, using exactly these keys: level_minus2, level_minus1, level_0, level_plus1, level_plus2."""


def is_enabled() -> bool:
    return config.AI_ENABLED and bool(os.getenv("GROQ_API_KEY"))


def _call_model(prompt: str) -> str:
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps({
            "model": config.AI_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }).encode(),
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}",
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())["choices"][0]["message"]["content"]


def draft_gas_levels(goal_statement: str, competency: str) -> Optional[Dict]:
    """Return a Draft dict with the five levels, or None if AI is off or the output is not usable."""
    if not is_enabled():
        return None
    try:
        raw = _call_model(PROMPT.format(goal=goal_statement, competency=competency))
        data = json.loads(raw)
    except Exception:
        return None
    if not isinstance(data, dict) or set(LEVEL_KEYS) - set(data):
        return None
    if not all(isinstance(data[k], str) and data[k].strip() for k in LEVEL_KEYS):
        return None
    out = {k: data[k].strip() for k in LEVEL_KEYS}
    out["status"] = "Draft"
    out["model"] = config.AI_MODEL
    return out
