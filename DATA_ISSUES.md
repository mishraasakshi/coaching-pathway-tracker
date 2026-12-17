# Data issues log

Found by `data_checks.py` (rules, not hard-coded row IDs) and shown in the app on the Data issues page.
Actions: **block** = row not used · **flag** = row used, problem shown · **correct** = fixed automatically with a note.

| # | File | Row | Issue | Action | How the tool handles it |
|---|---|---|---|---|---|
| 1 | coachees.csv | CE07 | Duplicate row (identical) | correct | First row kept, repeat ignored; CE07 counted once in caseload |
| 2 | coachees.csv | CE21 | coach_id C05 not in coaches.csv (only found by joining two files) | flag | Coachee kept; coach shown as "Unknown coach (C05)"; not counted in any caseload; warning on Partner view |
| 3 | goals.csv | G050 | coachee_id CE99 not in coachees.csv (join) | block | Goal not used |
| 4 | goals.csv | G005 | baseline_rating missing | flag | Goal kept; baseline shown as missing; latest rating still used |
| 5 | sessions.csv | S0014 | escalation_flag written as "yes" | correct | Read as Y, so the escalation alert still reaches the coach |
| 6 | sessions.csv | S0023 | gas_rating 3, outside −2..+2 | block | Session not used |
| 7 | sessions.csv | S0058 | gas_rating blank | block | Session not used |
| 8 | sessions.csv | S0092 | commitments kept (5) > made (3) | flag | Rating used; commitments left out of the "kept" percentage |
| 9 | sessions.csv | S0125 | session_date 2026-12-18, after the as-of date 10 Dec 2026 | block | Session not used (would otherwise change CE11's latest rating) |
| 10 | sessions.csv | S0161 | session_date 2026-06-26, before CE15's engagement start 2026-07-06 (join) | block | Session not used |
| 11 | sessions.csv | S0212 | date written as 22/09/2026 (DD/MM/YYYY) | correct | Converted to 2026-09-22 and used |

**Not data errors, but real findings shown as flags:** Coach Omar (C04) has 6 active coachees against a limit of 4;
CE05 and CE12 have had no session for 40 days; CE08 is stuck at 0 on both goals; CE14 kept 14% of commitments;
CE02 and CE17 have escalation flags (coach only).

Safety choices: an unrecognised escalation value is treated as **set** (safer to over-alert the coach than miss a
wellbeing concern). Issues about private fields are masked for every role except the coach.
