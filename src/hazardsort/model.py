"""Suggest a hazard group for a report, using the standard library only."""

import json
import math
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
LEAST_WORDS = 8


def terms(text):
    """The words and word pairs in a report. Numbers and registrations are ignored."""
    words = re.findall(r"(?<![a-z0-9-])[a-z]{2,}(?![a-z0-9])", text.lower().replace("’", "'"))
    return set(words) | {f"{a} {b}" for a, b in zip(words, words[1:], strict=False)}


def load(path=DATA / "model.json"):
    m = json.loads(Path(path).read_text())
    m["index"] = {t: i for i, t in enumerate(m["terms"])}
    return m


def classify(model, text, reasons=4):
    """[(hazard, probability, words that spoke for it)], most likely first."""
    if len(text.split()) < LEAST_WORDS:
        raise ValueError(f"the report needs at least {LEAST_WORDS} words")
    found = sorted(model["index"][t] for t in terms(text) if t in model["index"])
    if not found:
        raise ValueError("the report has no words this model knows")
    size = math.sqrt(sum(model["idf"][i] ** 2 for i in found))
    x = {i: model["idf"][i] / size for i in found}
    z = [b + sum(x[i] * w[i] for i in found) for b, w in zip(model["start"], model["weights"], strict=True)]
    top = max(z)
    e = [math.exp(v - top) for v in z]
    out = []
    for k, name in enumerate(model["hazards"]):
        push = sorted(((x[i] * model["weights"][k][i], model["terms"][i]) for i in found), reverse=True)
        out.append((name, e[k] / sum(e), [t for v, t in push[:reasons] if v > 0]))
    return sorted(out, key=lambda r: -r[1])
