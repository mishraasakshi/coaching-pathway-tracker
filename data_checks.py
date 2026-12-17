"""Load the 4 CSV files and check every row.

Nothing is edited by hand and no bad row is used silently. Each problem becomes an
issue with an action:
  - block:   the row is not used (reason shown on the Data issues page)
  - flag:    the row is used, but the problem is shown where it matters
  - correct: the row is fixed automatically and the fix is noted
"""
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd

import config


@dataclass
class Issue:
    file: str
    row_id: str
    problem: str
    action: str   # block | flag | correct
    handling: str


def _read(name: str, data_dir) -> pd.DataFrame:
    return pd.read_csv(data_dir / name, dtype=str, keep_default_na=False).apply(
        lambda col: col.str.strip())


def parse_date(text: str):
    """Return (date, note). ISO dates are expected; DD/MM/YYYY is corrected with a note."""
    try:
        return datetime.strptime(text, "%Y-%m-%d").date(), None
    except ValueError:
        pass
    try:
        d = datetime.strptime(text, "%d/%m/%Y").date()
        return d, f"date '{text}' read as DD/MM/YYYY -> {d.isoformat()}"
    except ValueError:
        return None, None


def parse_int(text: str) -> Optional[int]:
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


YES = {"y", "yes", "true", "1"}
NO = {"n", "no", "false", "0"}


def load(data_dir=None, as_of=None) -> Dict:
    data_dir = data_dir or config.DATA_DIR
    as_of = as_of or config.AS_OF
    issues: List[Issue] = []

    coaches = _read("coaches.csv", data_dir)
    coachees = _read("coachees.csv", data_dir)
    goals = _read("goals.csv", data_dir)
    sessions = _read("sessions.csv", data_dir)

    # ---- coaches ----
    coaches["max_active_coachees"] = coaches["max_active_coachees"].map(parse_int)
    for _, r in coaches[coaches["max_active_coachees"].isna()].iterrows():
        issues.append(Issue("coaches.csv", r.coach_id, "max_active_coachees is not a number",
                            "flag", "caseload limit check skipped for this coach"))

    # ---- coachees ----
    dup = coachees.duplicated("coachee_id", keep="first")
    for _, r in coachees[dup].iterrows():
        same = (coachees[coachees.coachee_id == r.coachee_id].drop_duplicates().shape[0] == 1)
        issues.append(Issue("coachees.csv", r.coachee_id,
                            "duplicate coachee row" + (" (identical)" if same else " (different values)"),
                            "correct", "kept the first row, ignored the repeat"))
    coachees = coachees[~dup].copy()

    for col in ("engagement_start", "engagement_end"):
        parsed = coachees[col].map(parse_date)
        coachees[col] = parsed.map(lambda p: p[0])
        for (_, r), (d, note) in zip(coachees.iterrows(), parsed):
            if d is None:
                issues.append(Issue("coachees.csv", r.coachee_id, f"{col} is not a valid date",
                                    "flag", "engagement date checks skipped for this coachee"))
            elif note:
                issues.append(Issue("coachees.csv", r.coachee_id, note, "correct", "date converted"))

    known_coaches = set(coaches.coach_id)
    for _, r in coachees[~coachees.coach_id.isin(known_coaches)].iterrows():
        issues.append(Issue("coachees.csv", r.coachee_id,
                            f"coach_id {r.coach_id} is not in coaches.csv",
                            "flag", "coachee kept; coach shown as 'Unknown coach'; not counted in any coach's caseload"))

    # ---- goals ----
    known_coachees = set(coachees.coachee_id)
    dup_g = goals.duplicated("goal_id", keep="first")
    for _, r in goals[dup_g].iterrows():
        issues.append(Issue("goals.csv", r.goal_id, "duplicate goal_id", "block", "repeat row not used"))
    goals = goals[~dup_g].copy()

    unknown = ~goals.coachee_id.isin(known_coachees)
    for _, r in goals[unknown].iterrows():
        issues.append(Issue("goals.csv", r.goal_id, f"coachee_id {r.coachee_id} is not in coachees.csv",
                            "block", "goal not used"))
    goals = goals[~unknown].copy()

    goals["baseline_rating"] = goals["baseline_rating"].map(parse_int)
    bad_base = goals["baseline_rating"].isna() | ~goals["baseline_rating"].between(config.RATING_MIN, config.RATING_MAX)
    for _, r in goals[bad_base].iterrows():
        issues.append(Issue("goals.csv", r.goal_id, "baseline_rating missing or outside -2..+2",
                            "flag", "goal kept; baseline shown as 'missing'; change from baseline not calculated"))
    goals.loc[bad_base, "baseline_rating"] = None

    level_cols = ["level_minus2", "level_minus1", "level_0", "level_plus1", "level_plus2"]
    for _, r in goals.iterrows():
        empty = [c for c in level_cols if not r[c]]
        if empty:
            issues.append(Issue("goals.csv", r.goal_id, f"empty GAS level(s): {', '.join(empty)}",
                                "flag", "goal kept; empty levels shown as 'not written'"))

    # ---- sessions ----
    goal_owner = dict(zip(goals.goal_id, goals.coachee_id))
    eng = coachees.set_index("coachee_id")[["engagement_start", "engagement_end"]].to_dict("index")
    seen_ids = set()
    keep_rows = []
    for _, r in sessions.iterrows():
        sid = r.session_id
        row = r.to_dict()

        def block(problem):
            issues.append(Issue("sessions.csv", sid, problem, "block", "session not used"))

        if sid in seen_ids:
            block("duplicate session_id"); continue
        seen_ids.add(sid)
        if r.goal_id not in goal_owner:
            block(f"goal_id {r.goal_id} is unknown or was blocked"); continue
        if r.coachee_id not in known_coachees:
            block(f"coachee_id {r.coachee_id} is not in coachees.csv"); continue
        if goal_owner[r.goal_id] != r.coachee_id:
            block(f"goal {r.goal_id} belongs to {goal_owner[r.goal_id]}, not {r.coachee_id}"); continue

        d, note = parse_date(r.session_date)
        if d is None:
            block(f"session_date '{r.session_date}' is not a valid date"); continue
        if note:
            issues.append(Issue("sessions.csv", sid, note, "correct", "date converted, session used"))
        if d > as_of:
            block(f"session_date {d} is after the as-of date {as_of}"); continue
        start, end = eng[r.coachee_id]["engagement_start"], eng[r.coachee_id]["engagement_end"]
        if start and d < start:
            block(f"session_date {d} is before the engagement start {start}"); continue
        if end and d > end:
            block(f"session_date {d} is after the engagement end {end}"); continue
        row["session_date"] = d

        rating = parse_int(r.gas_rating)
        if rating is None:
            block(f"gas_rating '{r.gas_rating}' is missing or not a number"); continue
        if not config.RATING_MIN <= rating <= config.RATING_MAX:
            block(f"gas_rating {rating} is outside -2..+2"); continue
        row["gas_rating"] = rating

        made, kept = parse_int(r.commitments_made), parse_int(r.commitments_kept)
        row["commitments_ok"] = True
        if made is None or kept is None or made < 0 or kept < 0 or kept > made:
            issues.append(Issue("sessions.csv", sid,
                                f"commitments kept ({r.commitments_kept}) / made ({r.commitments_made}) not valid",
                                "flag", "rating used; commitments left out of the 'kept' percentage"))
            row["commitments_ok"] = False
        row["commitments_made"], row["commitments_kept"] = made, kept

        for col in ("escalation_flag", "sponsor_checkin"):
            v = r[col].lower()
            if v in YES:
                row[col] = True
            elif v in NO:
                row[col] = False
            else:
                row[col] = col == "escalation_flag"   # unknown escalation is treated as set (safe side)
                issues.append(Issue("sessions.csv", sid, f"{col} value '{r[col]}' not recognised",
                                    "flag", f"treated as {'Y' if row[col] else 'N'}"))
                continue
            if r[col] not in ("Y", "N"):
                issues.append(Issue("sessions.csv", sid, f"{col} written as '{r[col]}'",
                                    "correct", f"read as {'Y' if row[col] else 'N'}"))
        keep_rows.append(row)

    sessions = pd.DataFrame(keep_rows)
    return {
        "coaches": coaches.reset_index(drop=True),
        "coachees": coachees.reset_index(drop=True),
        "goals": goals.reset_index(drop=True),
        "sessions": sessions.reset_index(drop=True),
        "issues": pd.DataFrame([asdict(i) for i in issues]),
        "as_of": as_of,
    }
