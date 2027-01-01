"""Say on each main page how far the code has moved on since the page was built.

refresh.py calls this. It never goes online: "newest" means the newest commit of the main branch that the local copy
knows about, so the line names that commit and its date. Run `git fetch` in the repository first for a current answer.
"""

import json
import re
import subprocess

import risks

MARK = "**How current is this?**"
PAGES = ("README.md", "start-here.md", "service-map.md", "what-could-go-wrong.md")


def git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def look(repo, commit):
    tags = (git(repo, "tag", "--points-at", commit) or "").splitlines()
    found = {"commit": commit, "date": git(repo, "log", "-1", "--format=%cs", commit), "newest": None, "behind": None,
             "newest_date": None, "tag": next((t for t in tags if re.fullmatch(r"[\w.+/-]+", t, re.A)), None)}
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        if new := git(repo, "rev-parse", "--verify", "-q", f"refs/remotes/{ref}^{{commit}}"):
            return found | {"newest": new, "newest_date": git(repo, "log", "-1", "--format=%cs", new),
                            "behind": int(git(repo, "rev-list", "--count", f"{commit}..{new}"))}
    return found


def changed(was, now):
    """Which kinds of risk come and go, by service. `now` is None when the newest code could not be scanned."""
    if now is None:
        return {"gone": None, "new": None}
    a, b = ({(r["rule"], r["service"]) for r in rows} for rows in (was, now))
    return {"gone": sorted(a - b), "new": sorted(b - a)}


def say(found):
    """One paragraph. A risk that is no longer found is not called fixed: the scan only knows that its rule is quiet."""
    built = f"`{found['commit'][:10]}`" + (f", {found['date']}" if found["date"] else "")
    text = f"{MARK} Built from {found['tag']} ({built})." if found["tag"] else f"{MARK} Built from {built}."
    if found["behind"] is None:
        return f"{text} It is not known whether newer code exists: the local copy has no main branch to compare with."
    if not found["behind"]:
        return f"{text} That includes the newest code in the local copy."
    count = f"{found['behind']} commit{'s' * (found['behind'] != 1)}"
    text += f" Newer code (`{found['newest'][:10]}`, {found['newest_date']}) has {count} that this page does not cover."
    if "gone" not in found:
        return text
    if found["gone"] is None:
        return f"{text} Its risks could not be checked."
    if not found["gone"] and not found["new"]:
        return f"{text} A scan of it finds the same risks."
    names = {k: ", ".join(f"{risks.TITLES[r].lower()} ({s})" for r, s in found[k]) for k in ("gone", "new")}
    return text + "".join(f" {label}: {names[k]}." for k, label in
                          (("gone", "No longer found there"), ("new", "New there")) if names[k])


def write(out, found):
    """Put the line under the title of each generated main page, replacing an earlier one."""
    (out / "freshness.json").write_text(json.dumps(found | {"says": say(found)}, indent=1) + "\n")
    for page in (out / name for name in PAGES):
        if page.exists():
            text = re.sub(rf"^{re.escape(MARK)}.*\n\n", "", page.read_text(), flags=re.M)
            text, done = re.subn(r"\A(# .*\n)\n*", lambda m: f"{m[1]}\n{say(found)}\n\n", text)
            if not done:
                raise RuntimeError(f"{page.name} has no title, so it cannot say how current it is")
            page.write_text(text)
