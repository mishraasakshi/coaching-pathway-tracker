"""Smoke test: every role screen renders on the sample data without errors."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.mark.parametrize("role", ["Coachee", "Coach", "Sponsor", "Partner"])
def test_role_renders(role):
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.sidebar.radio[0].set_value(role).run()
    assert not at.exception, at.exception
    text = " ".join(str(m.value) for m in at.markdown) + " ".join(str(e.value) for e in at.error)
    if role == "Coach":
        assert at.selectbox  # coach picker exists
    if role in ("Sponsor", "Partner", "Coachee"):
        assert "Refer under the wellbeing protocol" not in text


def test_coach_sees_escalation_alert_for_own_coachee():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.sidebar.radio[0].set_value("Coach").run()
    at.sidebar.selectbox[0].set_value("C01").run()      # CE02 (escalated) is coached by C01
    errors = " ".join(str(e.value) for e in at.error)
    assert "CE02: Refer under the wellbeing protocol" in errors


def test_coach_over_limit_shown():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.sidebar.radio[0].set_value("Coach").run()
    at.sidebar.selectbox[0].set_value("C04").run()      # Coach Omar: 6 active, limit 4
    assert any("Over caseload limit" in str(e.value) for e in at.error)
