"""Offline consistency checks for proposed scope. Does not inspect legal correctness."""
import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOCS = "start queue platform workflows forms drafting precedents matters evaluation".split()
PRE = dict(IN=30, BUY=35, SEL=30, LHD=35, COM=40, CLS=55, TEN=35,
           FIN=35, DED=40, NOT=35, CMP=30, REG=25, SPC=25)
CASES = dict(RP=25, LH=15, CA=15, CL=20, EN=15, LN=15, AU=10, DV=10, XT=10, WA=10, PS=5)
TASKS = "A1 A2 A3 A4 A5 B1 B2 B3 B4 B5 B6 R1 R2 R3 C4 C5 C6 T1 T2 F1 F2 G1 G2 E1 E2 W1 W2 W3 W4 J1 J2 C1 C2 C3 D1 D2 D3 D4".split()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def rows(text, key, width):
    result = {}
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        fields = [v.strip() for v in line.strip("|").split("|")]
        if not re.fullmatch(key, fields[0]):
            continue
        require(len(fields) == width and all(fields), "Malformed row " + fields[0])
        require(fields[0] not in result, "Duplicate " + fields[0])
        result[fields[0]] = fields
    return result


def ids(counts, digits):
    return {f"{prefix}{n:0{digits}d}" for prefix, limit in counts.items() for n in range(1, limit + 1)}


def check(text):
    prec = rows(text["precedents"], r"[A-Z]+\d+", 2)
    cases = rows(text["matters"], r"[A-Z]+\d+", 5)
    require(set(prec) == ids(PRE, 3), "Precedent IDs changed")
    require(set(cases) == ids(CASES, 2), "Matter IDs changed")
    require(len({v[1].casefold() for v in prec.values()}) == 450, "Duplicate precedent title")
    require(len({tuple(v[2:]) for v in cases.values()}) == 150, "Duplicate scenario")
    queue = rows(text["queue"], r"[A-Z]+\d+", 8)
    require(list(queue) == TASKS, "Unexpected ticket or order")
    phases = {f"{n:02}" for n in range(1, 15)}
    require({r[2] for r in queue.values()} == phases, "Missing phase")
    require(set(rows(text["start"], r"\d{2}", 4)) == phases, "Phase index")
    screens = re.findall(r"^\| (\d{2}) [^|]+\|", text["platform"], re.M)
    require(screens == [f"{n:02}" for n in range(1, 26)], "Screen sequence")
    require(set(rows(text["forms"], r"FM\d+", 3)) == {f"FM{n:02}" for n in range(1, 18)}, "Forms")
    stages = json.loads((ROOT / "knowledge/workflows/stages.json").read_text())
    require([r["id"] for r in stages] == list(rows(text["workflows"], "[a-z-]+", 4)), "Stage drift")
    seen = set()
    for key, deps, _, _, _, _, test, _ in queue.values():
        require((deps == "-") == (key == "A1"), "Unexpected root " + key)
        if deps != "-":
            require(set(deps.split()) <= seen, "Unknown or forward dependency " + key)
        require((ROOT / "tests" / f"test_{test}.py").is_file(), "Missing test " + test)
        seen.add(key)
    for name, body in text.items():
        for url in re.findall(r"\]\(([^)]+)\)", body):
            if not url.startswith(("https://", "#")):
                require((HERE / url.split("#")[0]).exists(), f"{name}: missing {url}")
        for block in re.findall(r"~~~json\n(.*?)\n~~~", body, re.S):
            json.loads(block)
        for match in re.findall(r"\b(?:" + "|".join(PRE.keys() | CASES.keys()) + r")\d{2,3}\b", body):
            require(match in prec or match in cases, f"{name}: invalid reference {match}")
    all_forms = []
    for path in ("knowledge/forms/catalogue.json", "knowledge/building-safety/forms.json"):
        all_forms.extend(json.loads((ROOT / path).read_text(encoding="utf8")))
    for form in all_forms:
        require(re.search(r"(?<![\w-])" + re.escape(form["code"]) + r"(?![\w-])", text["forms"]),
                "Review new catalogue code " + form["code"])
    return queue


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticket", choices=TASKS)
    parser.add_argument("--done", nargs="*", choices=TASKS, help="Only IDs with recorded completion evidence")
    args = parser.parse_args()
    task = check({name: (HERE / (name + ".md")).read_text(encoding="utf8") for name in DOCS})
    print(f"Plan structure OK: {len(task)} tickets, 14 phases, 25 screens, 15 stages, "
          "17 form packages, 450 proposed outputs, 150 scenario briefs.")
    if args.done is not None:
        done = set(args.done)
        eligible = []
        for key, row in task.items():
            missing = set(row[1].split()) - {"-"} - done
            if missing and (key in done or key == args.ticket):
                parser.error(f"{key} requires {sorted(missing)}")
            if not missing and key not in done:
                eligible.append(key)
        print("Eligible based on supplied IDs:", ", ".join(eligible) or "none")
        if not args.ticket and eligible:
            args.ticket = eligible[0]
    if args.ticket:
        _, deps, phase, title, paths, scope, test, gate = task[args.ticket]
        print(f"{args.ticket} / {phase} / {title}\nRequires {deps}\nInspect {paths}\n{scope}")
        print(f"PYTHONPATH=src python -m unittest discover -s tests -p test_{test}.py -v")
        print(f"Acceptance: {gate}\nCheck actual evidence in docs/IMPLEMENTATION_PROGRESS.md.")


if __name__ == "__main__":
    main()
