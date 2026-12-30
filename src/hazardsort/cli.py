"""Sort safety reports by hazard and keep a risk register."""

import argparse
import csv
import sys
import time
from pathlib import Path

from . import __version__, register
from . import hazards as hz


def main(argv=None):
    parser = argparse.ArgumentParser(prog="hazardsort", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("demo", help="show the recorded test results and sort made-up reports, offline")
    p.add_argument("--out", default="demo/index.html")
    p = sub.add_parser("sort", help="suggest hazard groups for one report, without saving")
    p.add_argument("report", help="a text file, or - for standard input")
    for name, text in (("add", "sort a report and add it to the register"), ("rate", "change a rating, with a reason"),
                       ("control", "add an action that lowers the risk"), ("close", "close an item"),
                       ("list", "the register as CSV, highest risk first"), ("check", "check the log and print its last hash")):  # fmt: skip
        p = sub.add_parser(name, help=text)
        p.add_argument("--register", default="register.jsonl")
        if name == "add":
            p.add_argument("report", help="a text file, or - for standard input")
        elif name not in ("list", "check"):
            p.add_argument("item", type=int)
        if name not in ("list", "check"):
            p.add_argument("--who", required=True, help="who makes the change")
        if name in ("rate", "close"):
            p.add_argument("--why", required=name == "rate", default="")
        if name == "rate":
            p.add_argument("--hazard", choices=list(hz.NAMES))
            p.add_argument("--severity", type=int)
            p.add_argument("--likelihood", type=int)
        if name == "control":
            p.add_argument("--action", required=True)
            p.add_argument("--owner", required=True)
            p.add_argument("--due", required=True, help="YYYY-MM-DD")
    p = sub.add_parser("train", help="fit and test again from the NTSB tables")
    p.add_argument("folder", help="folder with the exported CSV tables")
    p.add_argument("--out", default="data/model")
    args = parser.parse_args(argv)
    try:
        run(args)
    except ImportError as e:
        print(f"hazardsort: training needs scikit-learn ({e}). Run it with uv, which installs it", file=sys.stderr)
        return 2
    except (ValueError, OSError) as e:
        print(f"hazardsort: {e}", file=sys.stderr)
        return 2
    return 0


def text_of(path):
    return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")


def line(i):
    return f"item {i['item']}: {hz.NAMES[i['hazard']]}, severity {i['severity']}, likelihood {i['likelihood']}, {i['level']} risk"


def run(args):
    a = args
    if a.command == "demo":
        from . import demo

        start = time.time()
        print(demo.run(a.out))
        print(f"wrote {a.out} in {time.time() - start:.1f}s")
    elif a.command == "train":
        from .train import run as train

        r = train(a.folder, a.out)["small"]
        print(f"right first time {r['ours']['right']:.1%}, word counts {r['words']['right']:.1%}. Wrote {a.out}")
    elif a.command == "sort":
        from .model import classify, load

        for name, p, words in classify(load(), text_of(a.report))[:3]:
            print(f"{p:>4.0%}  {hz.NAMES[name]}  ({', '.join(words)})")
    elif a.command == "check":
        log = register.read(a.register)
        if not log:
            raise ValueError(f"{a.register} has no entries")
        print(f"{len(log)} entries, unbroken. Last hash: {log[-1]['hash']}")
    elif a.command == "list":
        w = csv.writer(sys.stdout)
        w.writerow(["item", "status", "level", "risk", "severity", "likelihood", "hazard", "rated_by", "controls", "next_due", "report"])
        now = register.items(register.read(a.register)).values()
        for i in sorted(now, key=lambda i: (i["status"] == "closed", -i["risk"], i["item"])):
            due = min((c["due"] for c in i["controls"]), default="")
            row = [i["item"], i["status"], i["level"], i["risk"], i["severity"], i["likelihood"], hz.NAMES[i["hazard"]], i["rated_by"], len(i["controls"]), due, i["report"]]
            w.writerow([f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v for v in row])  # no spreadsheet formulas
    else:
        if a.command == "add":
            from .model import load

            e = register.add(a.register, load(), text_of(a.report), a.who)
        elif a.command == "rate":
            e = register.rate(a.register, a.item, a.who, a.why, a.hazard, a.severity, a.likelihood)
        elif a.command == "control":
            e = register.control(a.register, a.item, a.who, a.action, a.owner, a.due)
        else:
            e = register.close(a.register, a.item, a.who, a.why)
        print(line(register.items(register.read(a.register))[e["item"]]))
