#!/usr/bin/env python3
"""Run security scanners on a clean export of an app's HEAD and keep only redacted results.

Exporting HEAD keeps build output and provider caches out of the scan, so the
result depends on the commit and not on the state of someone's working folder.
"""

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LIMIT = 55
OK_CODES = {"checkov": {0, 1}, "gitleaks": {0, 1}, "osv": {0, 1, 128}}


def run(name, cmd, cwd):
    """Return (name, status, stdout). Status is ok, missing, timeout or failed(rc)."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=LIMIT)
    except FileNotFoundError:
        return name, "missing", ""
    except subprocess.TimeoutExpired:
        return name, "timeout", ""
    tool = name.split(":")[0]
    return name, "ok" if p.returncode in OK_CODES[tool] else f"failed({p.returncode})", p.stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    commit = subprocess.check_output(["git", "-C", a.repo, "rev-parse", "HEAD"], text=True).strip()
    blob = subprocess.check_output(["git", "-C", a.repo, "archive", "HEAD"])
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        src.mkdir()
        tarfile.open(fileobj=io.BytesIO(blob)).extractall(src, filter="data")
        jobs = []
        for d in ("terraform", "helm", "crossplane", "k8s", ".github"):
            if (src / d).is_dir():
                jobs.append(
                    (f"checkov:{d}", ["checkov", "-d", d, "--compact", "--quiet", "-o", "json", "--skip-download"])
                )
        for f in src.glob("Dockerfile"):
            jobs.append(
                (
                    f"checkov:{f.name}",
                    ["checkov", "-f", f.name, "--compact", "--quiet", "-o", "json", "--skip-download"],
                )
            )
        leaks = Path(tmp) / "leaks.json"
        jobs.append(
            ("gitleaks", ["gitleaks", "dir", ".", "--redact", "--report-format", "json", "--report-path", str(leaks)])
        )
        for m in ("pom.xml", "package-lock.json", "go.mod", "uv.lock", "requirements.txt"):
            if (src / m).exists():
                jobs.append(
                    (f"osv:{m}", ["osv-scanner", "scan", "source", "--no-resolve", "-L", m, "--format", "json"])
                )
        with ThreadPoolExecutor(4) as ex:
            results = list(ex.map(lambda j: run(j[0], j[1], src), jobs))
        findings, status = [], {}
        for name, st, out in results:
            tool = name.split(":")[0]
            if tool == "gitleaks" and st == "ok":
                out = leaks.read_text() if leaks.exists() else "[]"
            try:
                data = json.loads(out) if out.strip() else None
            except json.JSONDecodeError:
                data, st = None, "unreadable"
            if st == "ok" and data is None:
                st = "no output"
            status[name] = st
            if st != "ok":
                continue
            if tool == "checkov":
                base = name.split(":")[1]
                for rep in data if isinstance(data, list) else [data]:
                    for c in rep.get("results", {}).get("failed_checks", []):
                        path = c["file_path"].lstrip("/")
                        if (src / base).is_dir() and not path.startswith(base + "/"):
                            path = f"{base}/{path}"
                        findings.append(
                            {
                                "tool": tool,
                                "rule": c["check_id"],
                                "title": c["check_name"],
                                "path": path,
                                "line": (c.get("file_line_range") or [1])[0] or 1,
                            }
                        )
            elif tool == "gitleaks":
                findings += [
                    {
                        "tool": tool,
                        "rule": x["RuleID"],
                        "title": "Possible secret",
                        "path": x["File"],
                        "line": x["StartLine"],
                    }
                    for x in data
                ]
            else:
                for r in data.get("results", []):
                    for p in r.get("packages", []):
                        for v in p.get("vulnerabilities", []):
                            findings.append(
                                {
                                    "tool": tool,
                                    "rule": v["id"],
                                    "title": v.get("summary", ""),
                                    "package": p["package"]["name"],
                                    "version": p["package"]["version"],
                                    "severity": v.get("database_specific", {}).get("severity", "UNKNOWN"),
                                    "path": name.split(":")[1],
                                    "line": 1,
                                }
                            )
    a.out.write_text(json.dumps({"commit": commit, "status": status, "findings": findings}, indent=1))
    print(json.dumps(status), "findings:", len(findings))


if __name__ == "__main__":
    main()
