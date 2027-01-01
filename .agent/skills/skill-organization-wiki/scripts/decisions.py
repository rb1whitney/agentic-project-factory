"""Read the choices a system's code shows, and the reasons people wrote beside them. Used by wiki.py and review.py.

A choice is visible in code; the reason usually is not. When nobody wrote one down, this says so and never guesses.
"""

import collections
import re
import subprocess

import risks

NAME = r'((?:["`\w]+\.)?["`\w]+)'
SQL = [  # each needs a whole statement around it, so the word "from" in a sentence does not count
    re.compile(rf"\bselect\b[^;]{{1,600}}?\bfrom\s+{NAME}", re.I),
    re.compile(rf"\bselect\b[^;]{{1,900}}?\bjoin\s+{NAME}\s+(?:\w+\s+)?on\b", re.I),
    re.compile(rf"\binsert\s+into\s+{NAME}\s*(?:\(|values|select)", re.I),
    re.compile(rf"\bupdate\s+{NAME}\s+set\b", re.I),
    re.compile(rf"\bdelete\s+from\s+{NAME}", re.I),
    re.compile(rf"\block\s+table\s+{NAME}", re.I),
]
MAPPED = re.compile(r"[@\[]Table\(([^)]*)\)|:\s*(?:\w*IdTable|Table)\(\s*\"(\w+)\"")
ENTITY = re.compile(r"@Entity\b(?:\s*@(?!Table)\w+(?:\([^)]*\))?)*\s*(?:public |data |open |final )*class (\w+)")
COMMENT = re.compile(r"^\s*(?://+|#|\*|/\*+|--)\s?(.*?)(?:\*/)?\s*$")
REASON = re.compile(
    r"\bbecause\b|so that|\bto (avoid|prevent|stop|keep)\b|workaround|instead of|intentional|deliberate|on purpose"
    r"|by design|trade-?off|otherwise|we (decided|chose)|prevent that",
    re.I,
)
STATED = re.compile(r"workaround|intentional|deliberate|on purpose|by design|trade-?off|we (decided|chose)", re.I)
COSTS = {
    "paid-then-failed": "Customers can pay for an order that does not exist",
    "repeat-charges": "A retry or a double click can charge twice",
    "saved-and-sent": "Other services can act on something that was never saved",
    "unconfirmed-messages": "Messages can be lost while the sender reports success",
    "messages-marked-done-early": "A message that failed is never tried again",
    "ignored-failure": "The failure goes unnoticed",
    "no-time-limit": "One service that hangs holds up the ones that call it",
}
CHOICES = {
    "paid-then-failed": "Payment is taken before the remaining steps, with no refund if one fails",
    "repeat-charges": "Payment requests carry nothing that marks a repeat",
    "saved-and-sent": "Other services are told before the database save is final",
    "unconfirmed-messages": "Messages are sent without waiting for confirmation",
    "messages-marked-done-early": "Messages are marked as done on a timer, not when their work is saved",
    "ignored-failure": "A failed step is ignored",
    "no-time-limit": "Calls to other services have no time limit",
}


def tidy(table):
    return re.sub(r"[\"`]", "", table).lower()


def tables(text_of, files):
    """{table: file:line} for every table a service's own code names."""
    found = {}

    def add(name, f, text, pos):
        found.setdefault(tidy(name), f"{f}:{text.count(chr(10), 0, pos) + 1}")

    for f in files:
        if risks.SKIP.search(f) or not risks.CODE.search(f):
            continue
        # Blank out comments, keeping line numbers, so prose is never read as a query
        text = "\n".join("" if COMMENT.match(row) else row for row in text_of(f).split("\n"))
        for pattern in SQL:
            for m in pattern.finditer(text):
                add(m[1], f, text, m.start(1))
        for m in MAPPED.finditer(text):
            inside = m[1] or f'"{m[2]}"'
            name = re.search(r'(?:name\s*=\s*)?"([\w.]+)"', re.sub(r'schema\s*=\s*"\w+"', "", inside, flags=re.I))
            schema = re.search(r'schema\s*=\s*"(\w+)"', inside, re.I)
            if name:
                add(f"{schema[1]}.{name[1]}" if schema else name[1], f, text, m.start())
        for m in ENTITY.finditer(text):  # Spring names the table after the class unless told otherwise
            add(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", m[1]), f, text, m.start())
    return found


def same(a, b):
    """`orders` and `sales.orders` may be one table; `sales.orders` and `stock.orders` are not."""
    return a == b or (("." in a) != ("." in b) and a.split(".")[-1] == b.split(".")[-1])


def shared_tables(mine, theirs):
    return sorted({max(a, b, key=len) for a in mine for b in theirs if same(a, b)})


def written_reason(lines, number, pattern=REASON):
    """The comment directly above a line, or at its end, when it gives a reason. {text, line} or None."""
    row = lines[number - 1] if 0 < number <= len(lines) else ""
    if (m := re.search(r"\s(?://|#)\s+(.+)$", row)) and pattern.search(m[1]):
        return {"text": m[1].strip(), "line": number}
    block, i = [], number - 1
    while i > 0 and (m := COMMENT.match(lines[i - 1])):
        block.insert(0, m[1].strip())
        i -= 1
    text = " ".join(b for b in block if b)
    return {"text": text, "line": i + 1} if pattern.search(text) else None


def stated(text_of, files):
    """Comments where someone says outright that they chose something: [(file:line, text)]"""
    out = []
    for f in files:
        if risks.SKIP.search(f) or not risks.CODE.search(f):
            continue
        lines, i = text_of(f).splitlines(), 0
        while i < len(lines):
            block, start = [], i
            while i < len(lines) and (m := COMMENT.match(lines[i])):
                block.append(m[1].strip())
                i += 1
            text = " ".join(b for b in block if b)
            if STATED.search(text) and len(text) < 600:
                out.append((f"{f}:{start + 1}", text))
            i += 1
    return out


def last_change(root, at):
    """The commit that last changed a line: {commit, date, subject}, or None without history."""
    f, _, line = at.rpartition(":")
    cmd = ["git", "-C", root, "blame", "--porcelain", "-L", f"{line},{line}", "HEAD", "--", f]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode or "\nboundary" in done.stdout:
        return None
    commit = done.stdout.split(" ", 1)[0]
    show = ["git", "-C", root, "show", "-s", "--format=%cs%x00%s", commit]
    date, subject = subprocess.run(show, check=True, capture_output=True, text=True).stdout.strip().split("\0")
    return {"commit": commit, "date": date, "subject": subject}


def visible(facts, connections, trace, found, tables_of):
    """Choices the code shows, biggest first: {choice, who, cost, at}"""
    import understand

    out, users = [], collections.defaultdict(list)
    for c in connections:
        if c["used"]:
            users[c["to"]].append(c)
    for store, uses in users.items():
        label, kind = understand.product(trace.image(store)) or ("", "")
        who = sorted({c["from"] for c in uses})
        at = uses[0]["used"]
        if "queue" in label:
            readers = [n for n in who if understand.reads(n, connections, trace)]
            writers = [n for n in who if n not in readers]
            if readers and writers:
                out.append(
                    {
                        "choice": f"Work is handed to {' and '.join(readers)} through {store}, not by calling them",
                        "who": writers,
                        "cost": "The caller never learns if that work fails",
                        "at": at,
                    }
                )
        elif kind == "data" and len(who) > 1:
            common = sharing(who, tables_of)
            what = f"One database, {store}, serves several services"
            out.append(
                {
                    "choice": what
                    + (
                        f", which share {common[1]}"
                        if common[0]
                        else ", with separate tables"
                        if common[0] is not None
                        else ""
                    ),
                    "who": who,
                    "cost": "They all stop when it stops"
                    + (", and a table change can break each of them" if common[0] else ""),
                    "at": at,
                }
            )
        elif kind == "data":
            cost = (
                "What survives a restart depends on how it is set up" if "memory" in label else "It stops when it stops"
            )
            cost = cost.replace("It stops", f"{who[0]} stops", 1)
            out.append(
                {
                    "choice": f"Data is kept in {store} ({label[0].lower() + label[1:]})",
                    "who": who,
                    "cost": cost,
                    "at": at,
                }
            )
    for r in found:
        out.append(
            {
                "choice": CHOICES[r["rule"]],
                "who": [r["service"]],
                "cost": COSTS[r["rule"]],
                "at": r["at"][0],
                "why": r.get("why"),
            }
        )
    return out


def sharing(who, tables_of):
    """(True, 'orders') when services use the same table, (False, '') when they do not, (None, '') when unknown."""
    if any(not tables_of.get(n) for n in who):
        return None, ""
    both = sorted(
        {t for i, a in enumerate(who) for b in who[i + 1 :] for t in shared_tables(tables_of[a], tables_of[b])}
    )
    return bool(both), ", ".join(f"`{t}`" for t in both)
