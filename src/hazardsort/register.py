"""A risk register kept as an append-only log. Every line carries the hash of the line before it."""

import datetime as dt
import hashlib
import json
from pathlib import Path

from . import hazards as hz

FIRST = "0" * 64


def seal(entry):
    return hashlib.sha256(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read(path):
    """All entries, after checking that none was changed, removed from the middle or reordered."""
    path, out, before = Path(path), [], FIRST
    if not path.exists():
        return out
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            e = json.loads(line)
            stamp = e.pop("hash")
        except (json.JSONDecodeError, KeyError, AttributeError, TypeError):
            raise ValueError(f"{path} line {n} is damaged") from None
        if e.get("before") != before or seal(e) != stamp or e.get("n") != n:
            raise ValueError(f"{path} line {n} was changed after it was written, or a line before it is missing")
        out.append(e | {"hash": stamp})
        before = stamp
    return out


def append(path, action, who, item, now=None, /, **data):
    if not who.strip():
        raise ValueError("say who made the change")
    entries = read(path)
    now = now or dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    e = {"n": len(entries) + 1, "time": now, "who": who.strip(), "action": action, "item": item, "data": data,
         "before": entries[-1]["hash"] if entries else FIRST}  # fmt: skip
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(e | {"hash": seal(e)}, ensure_ascii=False) + "\n")
    return e


def items(entries):
    """The register as it stands: {number: item}."""
    out = {}
    for e in entries:
        d = e["data"]
        if e["action"] == "add":
            out[e["item"]] = {"item": e["item"], "opened": e["time"], "status": "open", "rated_by": "suggested", "controls": []} | d
        elif e["action"] == "rate":
            out[e["item"]] |= {k: v for k, v in d.items() if k != "why"} | {"rated_by": e["who"]}
        elif e["action"] == "control":
            out[e["item"]]["controls"].append(d)
        elif e["action"] == "close":
            out[e["item"]] |= {"status": "closed"}
    for i in out.values():
        i["risk"] = i["severity"] * i["likelihood"]
        i["level"] = hz.level(i["severity"], i["likelihood"])
    return out


def add(path, model, text, who, now=None):
    from .model import classify

    ranked = classify(model, text)
    best, p, words = ranked[0]
    record = model["record"][best]
    number = 1 + sum(e["action"] == "add" for e in read(path))
    return append(path, "add", who, number, now, report=" ".join(text.split()), hazard=best, chance=round(p, 3), words=words,
                  second=ranked[1][0], severity=record["severity"], likelihood=record["likelihood"])  # fmt: skip


def find(path, number):
    now = items(read(path))
    if number not in now:
        raise ValueError(f"there is no item {number} in {path}")
    if now[number]["status"] == "closed":
        raise ValueError(f"item {number} is closed")
    return now[number]


def rate(path, number, who, why, hazard=None, severity=None, likelihood=None, now=None):
    find(path, number)
    if not why.strip():
        raise ValueError("say why the rating changes")
    if hazard is not None and hazard not in hz.NAMES:
        raise ValueError(f"hazard must be one of {', '.join(hz.NAMES)}")
    for v in (severity, likelihood):
        if v is not None and v not in range(1, 6):
            raise ValueError("severity and likelihood go from 1 to 5")
    change = {k: v for k, v in (("hazard", hazard), ("severity", severity), ("likelihood", likelihood)) if v is not None}
    return append(path, "rate", who, number, now, why=why.strip(), **change)


def control(path, number, who, action, owner, due, now=None):
    find(path, number)
    if not action.strip() or not owner.strip():
        raise ValueError("a control needs an action and an owner")
    dt.date.fromisoformat(due)
    return append(path, "control", who, number, now, action=action.strip(), owner=owner.strip(), due=due)


def close(path, number, who, why, now=None):
    if not find(path, number)["controls"] and not why.strip():
        raise ValueError("an item with no control needs a reason to close")
    return append(path, "close", who, number, now, why=why.strip())
