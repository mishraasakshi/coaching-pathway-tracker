# AI log

**Tools used:** Claude Code (Claude) to explore the data and write the code, tests, docs and memo draft;
Groq (`openai/gpt-oss-120b`, configurable) inside the app for the optional GAS-level draft.
I directed the build, reviewed the outputs and recorded the demo myself.

| # | What was delegated to the AI | How it was checked | Result |
|---|---|---|---|
| 1 | Profile the 4 CSVs for errors (types, ranges, dates, joins between files) | Each flagged row was checked against the raw CSV | 11 issues confirmed; listed in `DATA_ISSUES.md` and on the Data issues page |
| 2 | Write the GAS score function | Hand calculation for CE01 from sessions.csv: G001 latest 2, G002 latest 1 → 1.5 | Matches; locked in by `test_gas_on_real_data_matches_hand_check` and `test_gas_uses_latest_rating_per_goal_not_all_ratings` |
| 3 | Build the role views and data issues page | Reviewed what each role can see against the brief's access rules | **AI error:** the first version showed the full data issues list to the Partner, including "S0014 escalation_flag written as 'yes'". That leaks a wellbeing escalation to a non-coach. Caught by reviewing the Partner screen against the brief. Fixed with `views.issues_for()`; prevented by `test_partner_issue_list_masks_escalation_details` |
| 4 | Write the AI draft function | Checked it receives only the goal statement and competency, and that broken output is rejected | Tested with stubbed responses (`test_ai_draft_rejects_bad_output`); a live call with a real key was not tested in the time box |
| 5 | Draft the one-page partner memo from the computed figures | Every number checked against the app and `DATA_ISSUES.md` (mean +1.17, 21 of 21 at 0+, flags, 11 issues) | Escalation details kept out because partners must not see them |
