# hazardsort

US charter and commuter airlines (Part 135) must have a safety management system by 28 May 2027, and a small one has nobody to sort written safety reports and rate the risk. hazardsort suggests a hazard group for each report, starts it with a rating from the public accident record, and keeps every later decision in a log that shows if it was changed.

![The demo page](demo/screenshot.png)

## Quick start

```sh
uv run hazardsort demo      # offline, writes demo/index.html
uv run pytest
```

To keep a register:

```sh
uv run hazardsort add report.txt --who "Safety lead"
uv run hazardsort rate 1 --who "Chief pilot" --why "Third one this year" --likelihood 5
uv run hazardsort control 1 --who "Chief pilot" --action "Crosswind training" --owner "Training" --due 2027-02-01
uv run hazardsort list > register.csv
uv run hazardsort check
```

## How it works

1. **Hazard group.** A logistic regression on words and word pairs picks one of 14 groups, such as "Engine or power loss". It was fitted on 18,490 accident and incident reports from 2008 to 2019, using the event type that investigators gave each one. The groups are ours; [hazards.py](src/hazardsort/hazards.py) lists the official event codes in each.
2. **Starting rating.** Severity is the share of past reports in the group with a death or serious injury. Likelihood is the number of Part 135 reports a year. Both come from 2010 to 2019 and turn into 1 to 5 by fixed cut-offs, which are our choice. The wording of the report never changes the rating.
3. **People decide.** Anyone can change a rating by giving a name and a reason. The first suggestion stays in the log.
4. **The log.** Each line holds a hash of its content and of the line before. `check` finds any line that was changed, removed or moved.

Running it needs only the Python standard library. No language model is used.

## Measured results

Tested on 260 Part 135 reports from 2020 to 2026, all later than anything used for fitting.

| | Right with the first suggestion | Right within the first two |
|---|---|---|
| hazardsort | 59.2% | 78.5% |
| Hand-written word count | 37.7% | 52.7% |
| Always the most common group | 13.1% | 32.7% |

The gain over the word count is 22 points (95% interval 14 to 28, resampling whole accidents). On all 7,708 reports from those years, whatever the kind of flying, it is right 68.6% of the time against 39.9%.

- **Short reports are harder.** Given only 60 words from the middle of each report, it is right 43.9% of the time against 20.1%.
- **When it is unsure, it says so.** Of the 77 reports it was at least 80% sure of, 84% were right. Of the 44 it was less than 40% sure of, 23% were.
- **Some groups are weak.** Weather was found in 28% of 18 cases and hard landings in 33% of 12. None of the 4 cabin and medical cases was found.
- **Starting severity.** Using each group's share of serious outcomes gives a Brier error of 0.168 on later accidents, against 0.182 for one average for all.

## Limits

- **Accident reports are not hazard reports.** The model learned from accidents written up by investigators. Reports inside an airline are shorter and mostly minor, and it has not been tested on them.
- The likelihood counts reports across all US Part 135 operators. It is not a rate per flight and says nothing about your own operation until a person changes it.
- 35 later reports had an event type of "unknown", "other" or one outside the groups, and 11 had no usable text. They are not in the test.
- 118 of the 260 test reports only had the investigators' analysis, not the factual account. On the other 142 it was right 59.9% of the time.
- The log can't show that lines were cut off its end. Note down the last hash that `check` prints.

## The rule

[14 CFR part 5](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-A/part-5), read 2026-12-31, issue of 2026-12-28:

- Section 5.9(a): existing Part 135 operators must have the system in place, and submit a declaration of compliance, "no later than May 28, 2027".
- Sections 5.53 and 5.55 ask for processes to identify hazards, assess risk and develop controls. Section 5.97(a) asks for records of these outputs, "retained for as long as the control remains relevant to the operation".

This tool can help with records for those sections. It does not make an operator compliant, and it is not legal or safety advice.

## Data

Aviation accident data of the National Transportation Safety Board. No reports are in this repo. See [DATA_LICENSES.md](DATA_LICENSES.md). The code is under the [MIT licence](LICENSE).
