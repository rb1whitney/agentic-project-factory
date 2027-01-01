"""Publish gates: a wiki needs a source for every claim, and an AI report needs a fact for every line."""

import re

BASIS = {"measured", "declared", "assumed", "unknown"}
SEVERITY = {"critical", "high", "medium", "low"}


def check_model(d, line_count):
    """Return a list of problems. line_count(path) gives the file's length at the scanned commit, or None."""
    bad, ids = [], set()
    for n in d["nodes"]:
        if n["id"] in ids:
            bad.append(f"duplicate id {n['id']}")
        ids.add(n["id"])
    items = (
        [(n["id"], n) for n in d["nodes"]]
        + [(f"{e['src']} {e['rel']} {e['dst']}", e) for e in d["edges"]]
        + [(x["id"], x) for x in d["risks"]]
    )
    for name, x in items:
        if x["basis"] not in BASIS:
            bad.append(f"{name}: unknown basis {x['basis']}")
        if not x["evidence"] and x["basis"] in ("measured", "declared"):
            bad.append(f"{name}: no evidence")
        for e in x["evidence"]:
            n = line_count(e["path"])
            if n is None:
                bad.append(f"{name}: no such file {e['path']}")
            elif not 1 <= e["line"] <= n:
                bad.append(f"{name}: {e['path']} has no line {e['line']}")
    for e in d["edges"]:
        bad += [f"edge points at missing {e[k]}" for k in ("src", "dst") if e[k] not in ids]
    bad += [f"{x['id']}: bad severity" for x in d["risks"] if x["severity"] not in SEVERITY]
    for k, v in d["metrics"].items():
        if v["basis"] not in BASIS or not v["method"]:
            bad.append(f"metric {k}: needs a basis and a method")
        money = re.search(r"cost|value|price|usd|spend|revenue|budget|saving", k, re.I) or re.fullmatch(
            r"money|currency|[A-Z]{3}", str(v.get("unit", ""))
        )
        if money and not re.fullmatch(r"[A-Z]{3}", str(v.get("currency", ""))):
            bad.append(f"metric {k}: money needs a currency")
    return bad


def check_report(text, facts):
    """Every line with a claim must cite real facts, and each number must be in the facts cited right after it.

    This catches invented numbers and missing sources. It cannot tell whether a sentence reads a fact
    fairly, so a person or a second model still has to review the wording.
    """
    bad = []
    for i, row in enumerate(text.splitlines(), 1):
        row = row.strip()
        if not row or (row.startswith("#") and not re.search(r"\d|\[F", row)) or re.fullmatch(r"[|\s:-]+", row):
            continue
        cited = re.findall(r"\[(F\d+)\]", row)
        if not cited:
            bad.append(f"line {i}: no fact cited")
            continue
        missing = [c for c in cited if c not in facts]
        if missing:
            bad.append(f"line {i}: no such fact {', '.join(missing)}")
            continue
        # Split so that a number is checked only against the citations that follow it
        loose, number = [], r"\d+(?:\.\d+)*"
        for claim, cites in re.findall(r"(.*?)((?:\s*\[F\d+\])+|$)", re.sub(r"^\d+\.\s", "", row)):
            have = set(re.findall(number, " ".join(facts[c] for c in re.findall(r"F\d+", cites))))
            loose += [n for n in re.findall(number, claim) if n not in have]
        if loose:
            bad.append(f"line {i}: numbers not in the cited facts: {', '.join(loose)}")
    return bad
