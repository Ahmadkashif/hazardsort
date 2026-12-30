# Data sources and terms

The MIT licence covers the code only.

- **Source:** National Transportation Safety Board (NTSB), downloadable aviation datasets, https://data.ntsb.gov/avdata, file `avall.zip` (accidents and incidents from 2008 on), created by the NTSB on 2026-12-01.
- **How fetched:** 2026-12-31, one download with a generic client name. The tables `events`, `aircraft`, `narratives` and `Events_Sequence` were exported to CSV with mdbtools (`mdb-export avall.mdb events > events.csv`, and so on).
- **Terms:** the NTSB's website policies say: "Content appearing on NTSB Web pages, in reports, recommendation, and public dockets, unless otherwise noted, was prepared by employees of the United States Government as part of their official duties and, therefore, is not subject to copyright. By publishing its reports and recommendations and opening public dockets, the NTSB has placed the contents prepared by its staff in the public domain. This material may be freely copied and, at your discretion, credited to the NTSB". Read 2026-12-31 at https://www.ntsb.gov/about/Pages/Website-Policies.aspx
- **Changes made:** each report was reduced to the set of words and word pairs in it, and its event code to one of 14 groups.
- **In this repo:** no reports. `model.json` holds 6,000 words and word pairs with their weights, and counts for each hazard group. A word had to appear in at least 40 reports, so names of people drop out. `results.json` holds summary scores.
- The reports in the demo and the tests are made up.

Courtesy: National Transportation Safety Board. The NTSB does not endorse this project.
