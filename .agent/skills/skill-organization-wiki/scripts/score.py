#!/usr/bin/env python3
"""Score generated facts against an answer key written without sight of the generator.

A question passes when every text or number in its `check` appears in the facts. Yes/no values cannot be
matched as text, so they are listed as not checked. An "unknown" question passes only if an owner question asks for it.
"""

import json
import re
import sys
from pathlib import Path

import yaml

OWNER_TOPICS = {
    "Q16": "annual_run_cost",
    "Q17": "users",
    "Q18": "on_call",
    "Q19": "uptime_promise",
    "Q20": "max_data_loss",
}


def leaves(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from leaves(v)
    elif isinstance(x, list):
        for v in x:
            yield from leaves(v)
    else:
        yield x


def main(key, facts, owner):
    text = "\n".join(json.loads(row)["fact"] for row in Path(facts).read_text().splitlines()).lower()
    plain = re.sub(r"[^a-z0-9./@:]+", " ", text)
    fields = Path(owner).read_text()
    passed, total = 0, 0
    commercial = (yaml.safe_load(fields) or {}).get("commercial")
    for q in yaml.safe_load(Path(key).read_text())["questions"]:
        if q["check"] == "unknown" and commercial is False:
            print("SKIP", q["id"], "business question, app is not commercial")
            continue
        total += 1
        if q["check"] == "unknown":
            ok, note = OWNER_TOPICS.get(q["id"], "\0") in fields, "asked of the owner"
            note = note if ok else "not asked of the owner"
        else:
            vals = list(leaves(q["check"]))
            miss = [
                v
                for v in vals
                if not isinstance(v, bool)
                and not re.search(
                    rf"(?<![a-z0-9]){re.escape(re.sub(r'[^a-z0-9./@:]+', ' ', str(v).lower()).strip())}(?![a-z0-9])",
                    plain,
                )
            ]
            skipped = sum(isinstance(v, bool) for v in vals)
            ok = not miss and skipped < len(vals)
            note = (f"missing {miss}" if miss else "") + (f" {skipped} yes/no not checked" if skipped else "")
        passed += ok
        print("PASS" if ok else "MISS", q["id"], q["question"][:70], "|", note)
    print(f"{passed}/{total}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
