# AI log

**Tools used:** Claude Code (Claude) to explore the data and write the code, tests and docs;
Groq (`openai/gpt-oss-120b`, configurable) inside the app for the optional GAS-level draft.

> Sakshi: review every entry, keep only what is true for your build, and add your own entries as you
> test and change things. The brief asks for 3–5 entries and at least one real AI error you caught.

| # | What I delegated to the AI | What I checked | Result |
|---|---|---|---|
| 1 | Profile the 4 CSVs for errors (types, ranges, dates, joins between files) | Opened the flagged rows in the CSVs myself | 11 issues confirmed; listed in `DATA_ISSUES.md` |
| 2 | Write the GAS score function | Hand-calculated CE01 from sessions.csv: G001 latest 2, G002 latest 1 → 1.5 | Matches; locked in by `test_gas_on_real_data_matches_hand_check` and `test_gas_uses_latest_rating_per_goal_not_all_ratings` |
| 3 | Build the role views and data issues page | Checked what each role can see | **AI error:** the first version showed the full data issues list to the Partner, including "S0014 escalation_flag written as 'yes'". That leaks a wellbeing escalation to a non-coach. Caught by reviewing the Partner screen against the brief's rule. Fixed with `views.issues_for()`; prevented by `test_partner_issue_list_masks_escalation_details` |
| 4 | Write the AI draft function | Made sure it receives only the goal statement and competency, and that broken output is rejected | Tested with stubbed responses (`test_ai_draft_rejects_bad_output`); live call not yet tested |
| 5 | _(add your own: e.g. a rule you changed, or something the AI got wrong when you tried it)_ | | |
