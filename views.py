"""What each role is allowed to see. The app only renders what these functions return,
so access rules live in one place and can be tested.

- coachee: own goals, levels, ratings, commitments. No private note, no escalation.
- coach:   own caseload, flags, private notes, escalation alert.
- sponsor: agreed goals and progress for one coachee. No private note, no escalation, no commitments.
- partner: caseload and outcomes for everyone. No private notes, no escalation details.
"""
import pandas as pd

ROLES = ["Coachee", "Coach", "Sponsor", "Partner"]
PRIVATE_COLS = ["private_note", "escalation_flag"]
ESCALATION_ALERT = "Refer under the wellbeing protocol"


def sessions_for(role: str, sessions: pd.DataFrame) -> pd.DataFrame:
    if role == "Coach":
        return sessions.copy()
    cols = [c for c in sessions.columns if c not in PRIVATE_COLS]
    if role == "Sponsor":
        cols = [c for c in cols if c not in ("commitments_made", "commitments_kept", "commitments_ok")]
    return sessions[cols].copy()


def issues_for(role: str, issues: pd.DataFrame) -> pd.DataFrame:
    """Data issues about private fields are masked for everyone except the coach."""
    out = issues.copy()
    if role != "Coach" and len(out):
        private = out.problem.str.contains("|".join(PRIVATE_COLS))
        out.loc[private, ["problem", "handling"]] = ["restricted field (visible to the coach only)", "handled"]
    return out


def flags_for(role: str, flags):
    """Only the coach sees the escalation flag."""
    if role == "Coach":
        return list(flags)
    return [f for f in flags if f != "ESCALATION"]
