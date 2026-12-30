# hazardsort: what it must do

**User:** the person who looks after safety at a small charter airline, with no safety analyst.

**Core idea:** suggest a hazard group for a written report, start it with a severity and likelihood taken from the public accident record, and keep every later decision in a log that shows if it was changed.

## Criteria

1. A report gets a hazard group, a chance, a second suggestion and the words that led to it. Reports that are too short are refused.
2. The groups are learned from accidents up to 2019 and tested on small-airline accidents from 2020 on, against a hand-written word count.
3. Severity and likelihood come from the 2010 to 2019 accident record by fixed, published cut-offs, never from the report's own wording.
4. A person can change any rating, and must give a name and a reason. The first suggestion stays in the log.
5. The log only grows. Changing, removing or reordering an earlier line is detected.
6. The register lists open items by risk, with controls, owners and due dates.
7. The demo runs offline, writes one self-contained page, and labels what is recorded and what is made up.

## Out of scope

Filing the declaration of compliance, deciding whether a risk is acceptable, trends across fleets, and training records.
