"""Fit on accidents up to 2019 and test on those from 2020 on. Needs the NTSB tables exported as CSV."""

import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np

from . import hazards as hz
from . import model as md
from . import rules

csv.field_size_limit(10**9)
FIT_THROUGH, TUNE, TEST = 2017, (2018, 2019), 2020
PENALTIES = (1.0, 3.0, 10.0)
LEAST_REPORTS = 40  # a word must appear in this many reports, so names of people and places drop out
MOST_TERMS = 6000
LONG = 40  # words
SMALL = "135"  # Part 135: charter, air taxi and commuter airlines
RECORD = range(2010, 2020)
ROUNDS = 1000


def table(folder, name):
    with open(Path(folder) / f"{name}.csv", newline="", encoding="utf-8", errors="replace") as f:
        yield from csv.DictReader(f)


def read(folder):
    """One row per aircraft with a known event, a hazard group and a report text."""
    events = {r["ev_id"]: r for r in table(folder, "events")}
    craft = {(r["ev_id"], r["Aircraft_Key"]): r for r in table(folder, "aircraft")}
    code = {(r["ev_id"], r["Aircraft_Key"]): r["Occurrence_Code"].strip()[-3:] for r in table(folder, "Events_Sequence") if r["Defining_ev"] == "1"}
    text = {(r["ev_id"], r["Aircraft_Key"]): r for r in table(folder, "narratives")}
    out = []
    for k, c in code.items():
        if k not in craft or k[0] not in events:
            continue
        n, e = text.get(k, {}), events[k[0]]
        factual, analysis = n.get("narr_accp", ""), n.get("narr_accf", "")
        words = factual if len(factual.split()) >= LONG else analysis if len(analysis.split()) >= LONG else ""
        out.append({"event": k[0], "year": int(e["ev_year"]), "part": craft[k]["far_part"].strip(), "hazard": hz.BY_CODE.get(c),
                    "text": words, "factual": words != "" and words is factual,
                    "serious": e["ev_highest_injury"] in ("FATL", "SERS")})  # fmt: skip
    return sorted(out, key=lambda r: (r["year"], r["event"]))


def record(rows, prior=20):
    """Severity and likelihood of each group from the Part 135 record, 2010 to 2019. Small groups lean on all operators."""
    out = {}
    for k in hz.HAZARDS:
        every = [r["serious"] for r in rows if r["hazard"] == k and r["year"] in RECORD]
        ours = [r["serious"] for r in rows if r["hazard"] == k and r["year"] in RECORD and r["part"] == SMALL]
        share = (sum(ours) + prior * np.mean(every)) / (len(ours) + prior)
        rate = len(ours) / len(RECORD)
        out[k] = {"reports": len(ours), "serious": round(float(share), 3), "a_year": round(rate, 2),
                  "severity": hz.band(share, hz.SEVERITY_CUTS), "likelihood": hz.band(rate, hz.LIKELIHOOD_CUTS)}  # fmt: skip
    return out


def design(bags, index, idf):
    from scipy.sparse import csr_matrix

    at = [sorted(index[t] for t in b if t in index) for b in bags]
    size = [np.sqrt(sum(idf[i] ** 2 for i in a)) or 1 for a in at]
    data = [idf[i] / s for a, s in zip(at, size, strict=True) for i in a]
    return csr_matrix((data, [i for a in at for i in a], np.cumsum([0] + [len(a) for a in at])), (len(at), len(index)))


def fit(rows, bags, penalty):
    from sklearn.linear_model import LogisticRegression

    n = Counter(t for b in bags for t in b)
    names = sorted(sorted((t for t in n if n[t] >= LEAST_REPORTS), key=lambda t: (-n[t], t))[:MOST_TERMS])
    index = {t: i for i, t in enumerate(names)}
    idf = [round(float(np.log(len(bags) / n[t])) + 1, 3) for t in names]
    lr = LogisticRegression(C=penalty, max_iter=300, tol=1e-3).fit(design(bags, index, idf), [r["hazard"] for r in rows])
    return {"hazards": lr.classes_.tolist(), "terms": names, "idf": idf, "start": lr.intercept_.round(3).tolist(),
            "weights": lr.coef_.round(2).tolist(), "index": index}  # fmt: skip


def chances(model, bags):
    x = design(bags, model["index"], model["idf"])
    z = x @ np.array(model["weights"]).T + np.array(model["start"])
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def grade(rows, order):
    """Share right with the first and with the first two suggestions, and the average over groups."""
    first = np.array([o[0] == r["hazard"] for r, o in zip(rows, order, strict=True)], float)
    two = np.array([r["hazard"] in o[:2] for r, o in zip(rows, order, strict=True)], float)
    groups = np.array([r["hazard"] for r in rows])
    return {"right": float(first.mean()), "in_two": float(two.mean()), "by_group": float(np.mean([first[groups == g].mean() for g in np.unique(groups)]))}, first


def gain(rows, a, b, seed=30):
    """95% interval of the gain in share right, resampling whole accidents."""
    _, inv = np.unique([r["event"] for r in rows], return_inverse=True)
    d, n = np.bincount(inv, a - b), np.bincount(inv)
    pick = np.random.default_rng(seed).integers(len(n), size=(ROUNDS, len(n)))
    return [float(v) for v in np.quantile(d[pick].sum(1) / n[pick].sum(1), [0.025, 0.975])]


def compare(rows, model, usual, bags=None, texts=None):
    texts = texts or [r["text"] for r in rows]
    p = chances(model, bags or [md.terms(t) for t in texts])
    ours, a = grade(rows, [[model["hazards"][i] for i in np.argsort(-q, kind="stable")] for q in p])
    simple, b = grade(rows, [rules.classify(t, usual) for t in texts])
    common, _ = grade(rows, [usual] * len(rows))
    sure = p.max(1)
    return {"reports": len(rows), "ours": ours, "words": simple, "common": common, "gain_95": gain(rows, a, b),
            "sure": [{"from": lo, "reports": int(m.sum()), "said": float(sure[m].mean()), "right": float(a[m].mean())}
                     for lo, hi in ((0, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)) if (m := (sure >= lo) & (sure < hi)).any()]}  # fmt: skip


def run(folder, out):
    rows = read(folder)
    use = [r for r in rows if r["hazard"] and r["text"]]
    bags = [md.terms(r["text"]) for r in use]
    pick = lambda test: [i for i, r in enumerate(use) if test(r)]  # noqa: E731
    part = lambda i: ([use[j] for j in i], [bags[j] for j in i])  # noqa: E731
    early, late = part(pick(lambda r: r["year"] <= FIT_THROUGH)), part(pick(lambda r: r["year"] in TUNE))
    tried = {}
    for c in PENALTIES:
        m = fit(*early, c)
        best = [m["hazards"][i] for i in chances(m, late[1]).argmax(1)]
        tried[str(c)] = float(np.mean([a == r["hazard"] for a, r in zip(best, late[0], strict=True)]))
    chosen = max(tried, key=tried.get)
    known = part(pick(lambda r: r["year"] < TEST))
    model = fit(*known, float(chosen))
    usual = [k for k, _ in Counter(r["hazard"] for r in known[0]).most_common()]
    usual += [k for k in hz.HAZARDS if k not in usual]
    small = pick(lambda r: r["year"] >= TEST and r["part"] == SMALL)
    every = pick(lambda r: r["year"] >= TEST)
    factual = [i for i in small if use[i]["factual"]]
    short = [" ".join(use[i]["text"].split()[LONG : LONG + 60]) for i in small]
    keep = [j for j, t in enumerate(short) if len(t.split()) >= 30]
    rec = record(rows)
    new = [r for r in rows if r["hazard"] and r["year"] >= TEST and r["part"] == SMALL]
    old = [r for r in rows if r["hazard"] and r["year"] in RECORD and r["part"] == SMALL]
    y = np.array([r["serious"] for r in new], float)
    by_group, flat = np.array([rec[r["hazard"]]["serious"] for r in new]), np.mean([r["serious"] for r in old])
    truth = np.array([r["hazard"] for r in (use[i] for i in small)])
    guess = np.array([model["hazards"][k] for k in chances(model, [bags[i] for i in small]).argmax(1)])
    results = {
        "fit": len(known[0]), "through": TEST - 1, "last_year": max(r["year"] for r in use), "tuning": tried, "terms": len(model["terms"]),
        "small": compare([use[i] for i in small], model, usual), "every": compare([use[i] for i in every], model, usual),
        "factual": compare([use[i] for i in factual], model, usual),
        "short": compare([use[small[j]] for j in keep], model, usual, texts=[short[j] for j in keep]),
        "groups": {k: {"reports": int((truth == k).sum()), "found": float((guess[truth == k] == k).mean()) if (truth == k).any() else None,
                       "a_year_since": round(sum(r["hazard"] == k for r in new) / (max(r["year"] for r in new) - TEST + 1), 2)} for k in hz.HAZARDS},
        "serious": {"reports": len(y), "share": float(y.mean()), "by_group": float(((by_group - y) ** 2).mean()), "flat": float(((flat - y) ** 2).mean())},
        "left_out": {"small_unsorted": sum(r["hazard"] is None and r["part"] == SMALL and r["year"] >= TEST for r in rows),
                     "small_no_text": sum(r["hazard"] is not None and not r["text"] and r["part"] == SMALL and r["year"] >= TEST for r in rows)},
    }  # fmt: skip
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    del model["index"]
    (out / "model.json").write_text(json.dumps(model | {"record": rec}, separators=(",", ":")) + "\n")
    (out / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    return results
