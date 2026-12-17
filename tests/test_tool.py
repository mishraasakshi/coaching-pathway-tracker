"""Run with: .venv/bin/pytest -q"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ai  # noqa: E402
import data_checks  # noqa: E402
import scoring  # noqa: E402
import views  # noqa: E402

AS_OF = date(2026, 12, 10)


def s(sid, gid, cid, d, rating, made=3, kept=3, esc=False, note="n"):
    return dict(session_id=sid, goal_id=gid, coachee_id=cid, session_date=d, gas_rating=rating,
                commitments_made=made, commitments_kept=kept, commitments_ok=kept <= made,
                sponsor_checkin=True, private_note=note, escalation_flag=esc)


# ---------- GAS formula ----------
def test_gas_uses_latest_rating_per_goal_not_all_ratings():
    goals = pd.DataFrame({"goal_id": ["G1", "G2"], "coachee_id": ["A", "A"]})
    sessions = pd.DataFrame([
        s("1", "G1", "A", date(2026, 9, 1), -2),
        s("2", "G1", "A", date(2026, 10, 1), 2),   # latest for G1
        s("3", "G2", "A", date(2026, 9, 15), 1),   # latest for G2
    ])
    score = scoring.gas_scores(goals, sessions).iloc[0]
    assert score.gas_score == 1.5          # (2 + 1) / 2, not mean of all three (0.33)


def test_gas_equal_weights_and_share_on_track():
    goals = pd.DataFrame({"goal_id": ["G1", "G2", "G3"], "coachee_id": ["A", "A", "B"]})
    sessions = pd.DataFrame([
        s("1", "G1", "A", date(2026, 9, 1), 0),
        s("2", "G2", "A", date(2026, 9, 1), -1),
        s("3", "G3", "B", date(2026, 9, 1), 1),
    ])
    scores = scoring.gas_scores(goals, sessions)
    assert scores.set_index("coachee_id").gas_score.to_dict() == {"A": -0.5, "B": 1.0}
    assert scoring.share_on_track(scores) == {"on_track": 1, "n": 2, "share": 0.5}


def test_gas_on_real_data_matches_hand_check():
    d = data_checks.load()
    scores = scoring.gas_scores(d["goals"], d["sessions"]).set_index("coachee_id")
    # CE01: G001 latest 2 (S0005), G002 latest 1 (S0010) -> 1.5, checked by hand in sessions.csv
    assert scores.loc["CE01", "gas_score"] == 1.5
    # CE11: the 2026-12-18 session (after the as-of date) must not be used
    assert "S0125" not in set(d["sessions"].session_id)


# ---------- flags ----------
def test_flags():
    sessions = pd.DataFrame([
        s("1", "G1", "A", date(2026, 10, 1), 0, made=4, kept=1),
        s("2", "G1", "A", date(2026, 10, 20), 0, made=4, kept=1),
        s("3", "G1", "A", date(2026, 11, 1), 0, made=4, kept=1, esc=True),
    ])
    flags = scoring.coachee_flags("A", sessions, AS_OF)
    text = " | ".join(flags)
    assert "No session in 39 days" in text
    assert "no rating change over the last 3 sessions" in text
    assert "25% of commitments kept" in text
    assert "ESCALATION" in flags


def test_no_flags_for_healthy_coachee():
    sessions = pd.DataFrame([
        s("1", "G1", "A", date(2026, 11, 1), -1),
        s("2", "G1", "A", date(2026, 11, 20), 0),
        s("3", "G1", "A", date(2026, 12, 5), 1),
    ])
    assert scoring.coachee_flags("A", sessions, AS_OF) == []


# ---------- data checks on the sample data ----------
def test_planted_errors_are_found():
    issues = data_checks.load()["issues"]
    found = set(zip(issues.row_id, issues.action))
    expected = {
        ("CE07", "correct"), ("CE21", "flag"), ("G050", "block"), ("G005", "flag"),
        ("S0014", "correct"), ("S0023", "block"), ("S0058", "block"), ("S0092", "flag"),
        ("S0125", "block"), ("S0161", "block"), ("S0212", "correct"),
    }
    assert expected <= found


def test_no_blocked_row_is_used():
    d = data_checks.load()
    blocked = set(d["issues"][d["issues"].action == "block"].row_id)
    assert not blocked & set(d["sessions"].session_id)
    assert not blocked & set(d["goals"].goal_id)
    assert d["sessions"].gas_rating.between(-2, 2).all()


# ---------- privacy ----------
def test_private_note_hidden_from_everyone_but_coach():
    d = data_checks.load()
    for role in ("Coachee", "Sponsor", "Partner"):
        cols = views.sessions_for(role, d["sessions"]).columns
        assert "private_note" not in cols and "escalation_flag" not in cols
    assert "private_note" in views.sessions_for("Coach", d["sessions"]).columns


def test_escalation_flag_only_for_coach():
    flags = ["No session in 40 days", "ESCALATION"]
    assert "ESCALATION" in views.flags_for("Coach", flags)
    for role in ("Coachee", "Sponsor", "Partner"):
        assert "ESCALATION" not in views.flags_for(role, flags)


# ---------- AI ----------
def test_ai_off_returns_nothing(monkeypatch):
    monkeypatch.setattr(ai, "is_enabled", lambda: False)
    assert ai.draft_gas_levels("Delegate more", "Delegation") is None


def test_ai_draft_rejects_bad_output(monkeypatch):
    monkeypatch.setattr(ai, "is_enabled", lambda: True)
    monkeypatch.setattr(ai, "_call_model", lambda prompt: '{"level_0": "only one level"}')
    assert ai.draft_gas_levels("Delegate more", "Delegation") is None


def test_ai_draft_accepts_good_output(monkeypatch):
    good = '{"level_minus2":"a","level_minus1":"b","level_0":"c","level_plus1":"d","level_plus2":"e"}'
    monkeypatch.setattr(ai, "is_enabled", lambda: True)
    monkeypatch.setattr(ai, "_call_model", lambda prompt: good)
    out = ai.draft_gas_levels("Delegate more", "Delegation")
    assert out["level_0"] == "c" and out["status"] == "Draft"


def test_partner_issue_list_masks_escalation_details():
    issues = data_checks.load()["issues"]
    partner = views.issues_for("Partner", issues)
    assert not partner.problem.str.contains("escalation").any()
    assert views.issues_for("Coach", issues).problem.str.contains("escalation").any()
