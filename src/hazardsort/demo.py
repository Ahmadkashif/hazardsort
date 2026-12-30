"""Show the recorded test results and run made-up reports through the register, offline."""

import json
import tempfile
from pathlib import Path

from . import hazards as hz
from . import register
from .model import DATA, load

# None of these events happened.
REPORTS = [
    "On short final in gusting wind the airplane ballooned. I held the nose up too long and we bounced twice and touched down hard. "
    "Maintenance found a wrinkle in the firewall and a bent propeller tip.",
    "In cruise the right engine began to run rough and lost partial power. We feathered nothing, turned back and landed on one good engine. "
    "The mechanic found a cracked cylinder.",
    "While the tug was pushing the airplane back from the gate, the left wing tip touched the tail of a parked airplane. "
    "The ramp was dark and there was no wing walker.",
    "Descending through scattered cloud at 4,000 feet we met severe turbulence near a thunderstorm. Two bags came loose in the cabin. "
    "The seat belt sign was on.",
]
PEOPLE = ("Safety lead", "Chief pilot")


def story(path, model):
    """A few days of a made-up register."""
    for n, text in enumerate(REPORTS):
        register.add(path, model, text, PEOPLE[0], now=f"2026-11-0{2 + n}T09:00:00+00:00")
    register.rate(path, 3, PEOPLE[1], "It has happened twice on our own ramp this year", likelihood=5, now="2026-11-06T10:00:00+00:00")
    register.control(path, 3, PEOPLE[1], "Two wing walkers for every night pushback", "Ramp manager", "2026-12-01", now="2026-11-06T10:05:00+00:00")
    return register.read(path)


def run(out="demo/index.html"):
    r, model = json.loads((DATA / "results.json").read_text()), load()
    with tempfile.TemporaryDirectory() as d:
        log = story(Path(d) / "register.jsonl", model)
    now = list(register.items(log).values())
    small = {k: model[k] for k in ("hazards", "terms", "idf", "start", "weights", "record")}
    data = {"r": r, "m": small, "log": log, "items": now, "names": hz.NAMES, "severity": hz.SEVERITY, "likelihood": hz.LIKELIHOOD, "reports": REPORTS}
    page = (DATA / "page.html").read_text().replace("/*DATA*/null", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return summary(r, now)


def summary(r, now):
    s = r["small"]
    lines = [
        "Recorded results of the held-out test (not recomputed here).",
        f"{s['reports']} accident reports from small airlines, {r['through'] + 1} to {r['last_year']}. Fitted on {r['fit']:,} from before that.", "",
        f"{'method':<28}{'right first':>12}{'in first two':>14}",
        f"{'hazardsort':<28}{s['ours']['right']:>12.1%}{s['ours']['in_two']:>14.1%}",
        f"{'hand-written word count':<28}{s['words']['right']:>12.1%}{s['words']['in_two']:>14.1%}",
        f"{'always the usual group':<28}{s['common']['right']:>12.1%}{s['common']['in_two']:>14.1%}", "",
        "Sorted now: made-up reports, highest risk first.",
    ]  # fmt: skip
    for i in sorted(now, key=lambda i: -i["risk"]):
        lines.append(f"  {i['level']:<7}{i['risk']:>3}  {hz.NAMES[i['hazard']]:<32} {i['report'][:44]}...")
    return "\n".join(lines)
