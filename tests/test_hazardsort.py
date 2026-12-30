import csv
import io
import json
import os
import random
import re

import pytest

from hazardsort import cli, demo, register, rules
from hazardsort import hazards as hz
from hazardsort.model import DATA, classify, load, terms

MODEL = load()
HARD = demo.REPORTS[0]


def text(tmp_path, words, name="r.txt"):
    p = tmp_path / name
    p.write_text(words)
    return str(p)


def test_a_report_gets_ranked_groups_and_reasons():
    out = classify(MODEL, HARD)
    assert {h for h, *_ in out} == set(hz.HAZARDS) and sum(p for _, p, _ in out) == pytest.approx(1)
    assert out[0][0] == "landing" and out[0][1] > out[1][1]
    assert out[0][2] and set(out[0][2]) <= terms(HARD)


def test_short_or_unknown_text_is_refused():
    with pytest.raises(ValueError, match="at least 8 words"):
        classify(MODEL, "engine failure")
    with pytest.raises(ValueError, match="no words this model knows"):
        classify(MODEL, "zzq " * 9)


def test_numbers_and_registrations_are_not_words():
    assert terms("N123AB struck 2 birds at KJFK-22, N9") == {"struck", "birds", "at", "kjfk", "struck birds", "birds at", "at kjfk"}


def test_event_codes_belong_to_one_group():
    codes = [c for _, v in hz.HAZARDS.values() for c in v.split()]
    assert len(codes) == len(set(codes)) == len(hz.BY_CODE)
    assert not {"000", "900", "990"} & set(codes)  # unknown and "other" are never guessed
    assert set(rules.WORDS) == set(hz.HAZARDS) == set(MODEL["hazards"])


def test_bands_and_levels():
    assert [hz.band(v, hz.LIKELIHOOD_CUTS) for v in (0, 0.3, 1, 4.9, 5)] == [1, 2, 3, 4, 5]
    assert [hz.level(*x) for x in ((1, 5), (2, 3), (3, 4))] == ["low", "medium", "high"]
    for r in MODEL["record"].values():
        assert r["severity"] == hz.band(r["serious"], hz.SEVERITY_CUTS) and r["likelihood"] == hz.band(r["a_year"], hz.LIKELIHOOD_CUTS)


def test_the_rating_comes_from_the_record_not_the_wording(tmp_path):
    log = tmp_path / "r.jsonl"
    a = register.add(log, MODEL, HARD, "A")["data"]
    b = register.add(log, MODEL, HARD + " Nobody was hurt and it was nothing serious at all.", "A")["data"]
    assert a["hazard"] == b["hazard"] and (a["severity"], a["likelihood"]) == (b["severity"], b["likelihood"])


def test_a_person_can_overrule_and_the_first_suggestion_stays(tmp_path):
    log = tmp_path / "r.jsonl"
    register.add(log, MODEL, HARD, "Safety lead")
    with pytest.raises(ValueError, match="say why"):
        register.rate(log, 1, "Chief pilot", " ", severity=5)
    with pytest.raises(ValueError, match="who"):
        register.rate(log, 1, "", "reason", severity=5)
    with pytest.raises(ValueError, match="1 to 5"):
        register.rate(log, 1, "Chief pilot", "reason", severity=6)
    register.rate(log, 1, "Chief pilot", "Third one this year", severity=5, likelihood=5)
    entries = register.read(log)
    item = register.items(entries)[1]
    assert (item["severity"], item["risk"], item["level"], item["rated_by"]) == (5, 25, "high", "Chief pilot")
    assert entries[0]["data"]["severity"] == MODEL["record"]["landing"]["severity"]


@pytest.mark.parametrize("damage", ["change", "remove", "swap", "garbage", "reseal"])
def test_changes_to_the_log_are_detected(tmp_path, damage):
    log = tmp_path / "r.jsonl"
    demo.story(log, MODEL)
    lines = log.read_text().splitlines()
    if damage == "change":
        lines[1] = lines[1].replace("cracked", "fine")
    elif damage == "remove":
        del lines[2]
    elif damage == "swap":
        lines[0], lines[1] = lines[1], lines[0]
    elif damage == "garbage":
        lines[3] = "{}"
    else:  # someone edits a line and works out its new hash: the next line still gives it away
        e = json.loads(lines[1])
        del e["hash"]
        e["data"]["severity"] = 1
        lines[1] = json.dumps(e | {"hash": register.seal(e)})
    log.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="line [1-4]"):
        register.read(log)


def test_controls_and_closing(tmp_path):
    log = tmp_path / "r.jsonl"
    register.add(log, MODEL, HARD, "A")
    with pytest.raises(ValueError, match="needs a reason"):
        register.close(log, 1, "A", "")
    with pytest.raises(ValueError):
        register.control(log, 1, "A", "Training", "B", "soon")
    register.control(log, 1, "A", "Crosswind training", "B", "2027-01-15")
    register.close(log, 1, "A", "")
    assert register.items(register.read(log))[1]["status"] == "closed"
    with pytest.raises(ValueError, match="is closed"):
        register.rate(log, 1, "A", "late", severity=1)
    with pytest.raises(ValueError, match="no item 9"):
        register.close(log, 9, "A", "x")


def test_commands_from_report_to_register(tmp_path, capsys):
    log = ["--register", str(tmp_path / "r.jsonl")]
    for words in (demo.REPORTS[3], "=HYPERLINK(1) " + demo.REPORTS[2]):
        assert cli.main(["add", text(tmp_path, words), "--who", "A", *log]) == 0
    assert cli.main(["rate", "2", "--who", "B", "--why", "seen twice", "--severity", "5", "--likelihood", "5", *log]) == 0
    assert cli.main(["control", "2", "--who", "B", "--action", "Wing walkers", "--owner", "C", "--due", "2027-02-01", *log]) == 0
    capsys.readouterr()
    assert cli.main(["list", *log]) == 0
    out = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert [r["item"] for r in out] == ["2", "1"]
    assert (out[0]["level"], out[0]["rated_by"], out[0]["next_due"]) == ("high", "B", "2027-02-01")
    assert out[0]["report"].startswith("'=")
    assert cli.main(["check", *log]) == 0
    assert "4 entries, unbroken" in capsys.readouterr().out
    assert cli.main(["sort", text(tmp_path, "too short")]) == 2
    assert cli.main(["check", "--register", str(tmp_path / "none.jsonl")]) == 2
    assert cli.main(["add", "nowhere.txt", "--who", "A", *log]) == 2
    assert "nowhere.txt" in capsys.readouterr().err


def fake(folder, change=None):
    """Small invented tables in the NTSB layout. Each hazard group has its own word."""
    r = random.Random(5)
    codes = {"240": "stall", "092": "bounced", "341": "engine", "901": "goose", "000": "mystery"}
    tables = {"events": [], "aircraft": [], "narratives": [], "Events_Sequence": []}
    for n in range(1300):
        year, (code, word) = 2008 + n % 15, r.choice(list(codes.items()))
        if change and year >= 2020:
            word = change
        k = {"ev_id": f"e{n}", "Aircraft_Key": "1"}
        tables["events"].append({"ev_id": f"e{n}", "ev_year": year, "ev_highest_injury": "FATL" if code == "240" else "NONE"})
        tables["aircraft"].append(k | {"far_part": "135 " if n % 2 else "091"})
        tables["narratives"].append(k | {"narr_accp": f"the pilot said the {word} came first " * 6, "narr_accf": ""})
        tables["Events_Sequence"] += [k | {"Occurrence_Code": "500" + code, "Defining_ev": "1"}, k | {"Occurrence_Code": "500150", "Defining_ev": "0"}]
    for name, rows in tables.items():
        with open(folder / f"{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)
    return folder


def test_training_learns_from_early_years_only(tmp_path):
    pytest.importorskip("sklearn")
    from hazardsort import train

    a = train.run(fake(tmp_path), tmp_path / "a")
    assert a["small"]["ours"]["right"] == 1 and a["left_out"]["small_unsorted"] > 0
    b = train.run(fake(tmp_path, change="engine"), tmp_path / "b")
    assert b["small"]["ours"]["right"] < 0.6
    assert (tmp_path / "a/model.json").read_text() == (tmp_path / "b/model.json").read_text()
    rec = load(tmp_path / "a/model.json")["record"]
    assert rec["flight"]["severity"] == 5 and rec["landing"]["severity"] == 1


def test_fast_and_plain_scoring_agree():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from hazardsort import train

    p = train.chances(MODEL, [terms(t) for t in demo.REPORTS])
    for row, t in zip(p, demo.REPORTS, strict=True):
        plain = {h: v for h, v, _ in classify(MODEL, t)}
        assert np.allclose(row, [plain[h] for h in MODEL["hazards"]])


def test_demo_is_self_contained_and_labelled(tmp_path, capsys):
    out = tmp_path / "demo/index.html"
    assert cli.main(["demo", "--out", str(out)]) == 0
    said, page = capsys.readouterr().out, out.read_text()
    assert "not recomputed here" in said and "made-up reports" in said and "made up" in page
    assert not re.search(r"(src|href)=|@import|url\(|fetch\(", page.replace("\\", "")) and "/*DATA*/" not in page


def test_page_claims_match_the_results():
    r = json.loads((DATA / "results.json").read_text())
    assert r["small"]["gain_95"][0] > 0 and r["small"]["ours"]["right"] > r["small"]["words"]["right"]


def test_no_reports_are_shipped():
    assert {p.name for p in DATA.iterdir()} == {"model.json", "results.json", "page.html"}
    assert not re.search(r"\bn\d+[a-z]*\b", " ".join(MODEL["terms"])) and max(len(t.split()) for t in MODEL["terms"]) == 2


@pytest.mark.skipif("HAZARDSORT_DATA" not in os.environ, reason="needs the NTSB tables, see DATA_LICENSES.md")
def test_published_results_repeat_on_the_real_tables(tmp_path):
    from hazardsort import train

    train.run(os.environ["HAZARDSORT_DATA"], tmp_path)
    for name in ("model.json", "results.json"):
        assert (tmp_path / name).read_text() == (DATA / name).read_text()
