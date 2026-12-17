# Tool A: 1:1 Coaching Pathway Tracker (MVP)

A small Streamlit app that turns each manager's coaching goals into a pathway the coachee, coach,
sponsor and White Spaces partner can each see, with only what their role needs.
All calculations use the as-of date **10 Dec 2026** and the 4 sample CSV files, unedited.

## Run it (3 commands)

First unzip White Spaces' `toolA_coaching.zip` into `data/`, so the files are at `data/toolA_coaching/*.csv`.
(The sample data is not committed because it is for shortlisted candidates only.)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Tests: `pytest -q` (19 tests: GAS formula, flags, planted data errors, privacy rules, AI switch, every role screen).

## What I built (all must-haves)

| Must-have | Where |
|---|---|
| Load the 4 CSVs without editing them | `data_checks.py` |
| Pathway per coachee: 5 levels, baseline (◆), latest (●), trend chart | Coachee / Sponsor / Coach views |
| GAS score = mean of latest goal ratings, share at 0 or above, formula on screen | `scoring.py`, "How the GAS score is calculated" |
| Coach caseload flags: >28 days, no change over 3 sessions, <50% commitments kept, escalation, coach over limit | `scoring.py`, Coach → Who needs attention |
| Role switch; sponsor never sees the private note | `views.py` (one place for access rules) |
| Escalation: only the coach sees "Refer under the wellbeing protocol"; AI never sees notes | `views.py`, `ai.py` |
| Data checks: bad rows listed, never used silently | Data issues page, `DATA_ISSUES.md` |

**Should-haves done:** AI draft of the five GAS levels (coach edits and approves; approval saved with
name and time in `approvals.json`), and splits by finance vs non-finance role and nationalisation track.

## AI switch

AI is **off by default** and the tool works fully without it. To turn it on:
`AI_ENABLED=1 GROQ_API_KEY=... streamlit run app.py`. All AI calls are in `ai.py`, and the model name is in
`config.py`, so a UAE- or KSA-hosted model can be swapped in by editing those two files only. The AI receives
only the goal statement and competency, never names, session data, private notes or escalation flags.
Its output must pass a check (all five levels present) and is labelled **Draft** until a coach approves it.

## Rules you can change in one line

All thresholds are in `config.py` (`NO_SESSION_DAYS`, `FLAT_SESSIONS`, `MIN_COMMITMENTS_KEPT`, `AS_OF`).

## What I left out, and why

- **Pre-session brief and Arabic RTL layout** (should-haves): time box; the AI draft was the more useful one to show.
- **Login**: out of scope per the brief; the role switch is a demo, not security.
- **Real privacy enforcement**: in a real product, access would be enforced on a server, not just in the UI.
- **Live AI call not tested end to end** in this build: the AI path is tested with a stubbed model response
  (valid and invalid output). A real key is needed to try it live.
- **Definitions I chose** (stated on screen): "no session in 28 days" uses the latest valid session of any goal;
  "no change over 3 sessions" is checked per goal; "commitments kept" uses all valid sessions in the engagement;
  "active coachee" means the as-of date is inside the engagement dates.
