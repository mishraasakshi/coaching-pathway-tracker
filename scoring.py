"""GAS scores, trends and coach caseload flags. Pure functions on the cleaned data."""
from typing import Dict, List

import pandas as pd

import config

GAS_FORMULA = (
    "Coachee GAS score = mean of the coachee's latest rating on each goal (equal weights, -2 to +2).\n"
    "Share on track = coachees with a GAS score >= 0 / coachees with a GAS score."
)


def latest_ratings(sessions: pd.DataFrame) -> pd.DataFrame:
    """One row per goal: the rating from that goal's most recent valid session."""
    if sessions.empty:
        return pd.DataFrame(columns=["goal_id", "coachee_id", "session_date", "gas_rating"])
    s = sessions.sort_values(["goal_id", "session_date", "session_id"])
    return s.groupby("goal_id", as_index=False).tail(1)[["goal_id", "coachee_id", "session_date", "gas_rating"]]


def gas_scores(goals: pd.DataFrame, sessions: pd.DataFrame) -> pd.DataFrame:
    """Per coachee: GAS score (mean of latest goal ratings), goals rated, goals without a rating."""
    latest = latest_ratings(sessions)
    rows = []
    for cid, g in goals.groupby("coachee_id"):
        rated = latest[latest.goal_id.isin(g.goal_id)]
        rows.append({
            "coachee_id": cid,
            "gas_score": round(rated.gas_rating.mean(), 2) if len(rated) else None,
            "goals_rated": len(rated),
            "goals_not_rated": len(g) - len(rated),
        })
    return pd.DataFrame(rows)


def share_on_track(scores: pd.DataFrame) -> Dict:
    s = scores.dropna(subset=["gas_score"])
    n = len(s)
    k = int((s.gas_score >= 0).sum())
    return {"on_track": k, "n": n, "share": round(k / n, 3) if n else None}


def goal_trend(sessions: pd.DataFrame, goal_id: str) -> pd.DataFrame:
    return sessions[sessions.goal_id == goal_id].sort_values("session_date")[["session_date", "gas_rating"]]


def coachee_flags(coachee_id: str, sessions: pd.DataFrame, as_of) -> List[str]:
    """Reasons this coachee needs the coach's attention (empty list = none)."""
    s = sessions[sessions.coachee_id == coachee_id]
    flags = []
    if s.empty:
        flags.append("No valid sessions yet")
        return flags

    days = (as_of - s.session_date.max()).days
    if days > config.NO_SESSION_DAYS:
        flags.append(f"No session in {days} days (rule: more than {config.NO_SESSION_DAYS})")

    for gid, g in s.sort_values("session_date").groupby("goal_id"):
        last = g.gas_rating.tolist()[-config.FLAT_SESSIONS:]
        if len(last) == config.FLAT_SESSIONS and len(set(last)) == 1:
            flags.append(f"{gid}: no rating change over the last {config.FLAT_SESSIONS} sessions (stuck at {last[0]:+d})")

    ok = s[s.commitments_ok]
    made = ok.commitments_made.sum()
    if made:
        share = ok.commitments_kept.sum() / made
        if share < config.MIN_COMMITMENTS_KEPT:
            flags.append(f"Only {share:.0%} of commitments kept (rule: below {config.MIN_COMMITMENTS_KEPT:.0%})")

    if s.escalation_flag.any():
        flags.append("ESCALATION")
    return flags


def active_coachees(coachees: pd.DataFrame, as_of) -> pd.DataFrame:
    start_ok = coachees.engagement_start.map(lambda d: d is None or d <= as_of)
    end_ok = coachees.engagement_end.map(lambda d: d is None or d >= as_of)
    return coachees[start_ok & end_ok]


def coach_caseload(coaches: pd.DataFrame, coachees: pd.DataFrame, as_of) -> pd.DataFrame:
    active = active_coachees(coachees, as_of)
    counts = active.groupby("coach_id").size()
    out = coaches[["coach_id", "coach_name", "max_active_coachees"]].copy()
    out["active_coachees"] = out.coach_id.map(counts).fillna(0).astype(int)
    out["over_limit"] = out.apply(
        lambda r: pd.notna(r.max_active_coachees) and r.active_coachees > r.max_active_coachees, axis=1)
    return out
