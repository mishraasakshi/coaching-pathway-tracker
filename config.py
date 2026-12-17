"""All settings and rule thresholds in one place, so a rule can be changed in one line."""
import os
from datetime import date
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data" / "toolA_coaching"

# Every date calculation uses this "as of" date (the data is as of 10 Dec 2026).
AS_OF = date(2026, 12, 10)

# GAS scale
RATING_MIN, RATING_MAX = -2, 2

# Coach caseload flags
NO_SESSION_DAYS = 28            # flag if the last session is older than this
FLAT_SESSIONS = 3               # flag if a goal's last N ratings are all the same
MIN_COMMITMENTS_KEPT = 0.50     # flag if fewer than this share of commitments were kept

# AI switch: the tool works fully with AI off (default).
AI_ENABLED = os.getenv("AI_ENABLED", "0") == "1"
AI_MODEL = os.getenv("AI_MODEL", "openai/gpt-oss-120b")   # change the model here only

APPROVALS_FILE = Path(__file__).parent / "approvals.json"
