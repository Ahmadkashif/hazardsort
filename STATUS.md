# Status: done

- **Tests:** `uv run pytest` in a clean copy: `19 passed, 1 skipped, 16 warnings in 3.32s`. The skipped test trains again on the real NTSB tables. With `HAZARDSORT_DATA=data/raw` set: `20 passed in 99.68s`, and it reproduced the shipped files exactly.
- **Demo:** `uv run hazardsort demo` (offline, under a second, writes `demo/index.html`). Looked at in desktop and phone widths.

| Criterion | Evidence (`tests/test_hazardsort.py`) |
|---|---|
| 1. Suggestion | `test_a_report_gets_ranked_groups_and_reasons`, `test_short_or_unknown_text_is_refused` |
| 2. Held-out test | `src/hazardsort/data/results.json`, `test_training_learns_from_early_years_only`, `test_published_results_repeat_on_the_real_tables` |
| 3. Rating from the record | `test_the_rating_comes_from_the_record_not_the_wording`, `test_bands_and_levels` |
| 4. People can overrule | `test_a_person_can_overrule_and_the_first_suggestion_stays` |
| 5. Log only grows | `test_changes_to_the_log_are_detected` |
| 6. Register | `test_controls_and_closing`, `test_commands_from_report_to_register` |
| 7. Demo | `test_demo_is_self_contained_and_labelled`, `test_page_claims_match_the_results` |

## Known gaps

- Learned and tested on accident reports, not on reports from inside an airline.
- Weak on weather, hard landings and cabin or medical cases.
- The log can't show that lines were cut off its end.
