#!/usr/bin/env python3
"""Find the ways a system can lose money, orders or uptime, from its source code alone. Runs nothing and calls no model.

  risks.py REPO OUT_DIR     read REPO (service folders come from OUT_DIR/service-map.json when there is one),
                            write OUT_DIR/what-could-go-wrong.md and OUT_DIR/what-could-go-wrong.json

ast-grep parses every language the same way into functions and calls. From those, each service gets an ordered list of
what it does to the outside world, followed through its own helper functions. The rules then look at that list.
"""

import collections
import json
import re
import subprocess
import sys
import time
from pathlib import Path

KINDS = {  # language: (functions, calls)
    "go": (["function_declaration", "method_declaration"], ["call_expression"]),
    "java": (["method_declaration", "constructor_declaration"], ["method_invocation"]),
    "kotlin": (["function_declaration"], ["call_expression"]),
    "csharp": (["method_declaration", "constructor_declaration"], ["invocation_expression"]),
    "typescript": (["function_declaration", "method_definition", "arrow_function"], ["call_expression"]),
    "tsx": (["function_declaration", "method_definition", "arrow_function"], ["call_expression"]),
    "javascript": (["function_declaration", "method_definition", "arrow_function"], ["call_expression"]),
    "python": (["function_definition"], ["call"]),
    "php": (["function_definition", "method_declaration"], ["member_call_expression", "function_call_expression"]),
    "rust": (["function_item"], ["call_expression"]),
    "ruby": (["method"], ["call"]),
}
SKIP = re.compile(
    r"(^|/)([\w-]*-?tests?|testFixtures|spec|cypress|node_modules|vendor|genproto|protos?|generated|build|dist|target)/"
    r"|[._](tests?|spec|cy|pb|pb2|pb2_grpc)\.|_grpc\.pb\.go$|Tests?\.(java|kt|cs)$|\.min\.js$|\.d\.ts$"
)
MONEY = re.compile(r"^(charge|pay|capture|debit|transfer|withdraw|payout|settle|purchase)(?![a-z])", re.I)
READ = re.compile(
    r"^(get|list|search|find|fetch|read|load|quote|convert|check|is|has|count|lookup|query|resolve)", re.I
)
UNDO = re.compile(
    r"refund|void(Charge|Payment)|revers(e|al)|compensat|rollback|cancel(Charge|Payment|Order)|outbox|saga", re.I
)
KEY = re.compile(r"idempot|request_?id|dedup|order_?id|transaction_?key", re.I)
LIMIT = re.compile(
    r"WithTimeout|WithDeadline|withDeadline|deadline|timeout|AbortSignal|\bsignal\s*:|TimeLimiter|CancelAfter", re.I
)
HTTP = re.compile(
    r"(?:^|\.)(?:httpClient|http|client|restTemplate|restClient|requests|httpx|axios|session|webClient)"
    r"\.(?:Do|get|post|put|patch|delete|request|exchange|getFor\w+|postFor\w+|send|execute|PostAsync|GetAsync|SendAsync)$"
    r"|^(?:window\.)?fetch$|^axios$",
    re.I,
)
QUEUE = re.compile(
    r"(kafkaTemplate|producer|rabbitTemplate|publisher|streamBridge)\w*\.(send|produce|publish|convertAndSend|input)$",
    re.I,
)
WEAK_ACK = re.compile(
    r"RequiredAcks\s*=\s*\w*\.?NoResponse|\bAcks\.None\b|ACKS_CONFIG\W+[\"']?[0]\b|\backs\b[\"']?\s*[:=,]\s*[\"']?0\b"
)
AUTO_COMMIT = re.compile(
    r"(?:EnableAutoCommit|ENABLE_AUTO_COMMIT_CONFIG|enable[._-]auto[._-]commit)\W+[\"']?true\b", re.I
)
CLIENT = re.compile(
    r"(?<!eature)(Client|Gateway)$|^client$"
)  # Feign, Retrofit and hand-written clients with no body here
SET_ELSEWHERE = re.compile(r"(read|response|call|connect)[-_]?timeout|TimeLimiter|HttpClient\.Timeout", re.I)
HAS_DEFAULT = re.compile(r"\bawc::|\blocust\b")  # awc gives up after 5 s; locust is a test tool
OUTBOX = re.compile(r"eventuate|outbox|debezium", re.I)  # these send only what was saved
BUILD = re.compile(r"(^|/)(Dockerfile|pom\.xml|build\.gradle(\.kts)?|go\.mod|package\.json|Cargo\.toml|[^/]+\.csproj)$")
CONFIG = re.compile(r"(^|/)(application|bootstrap)[\w.-]*\.(ya?ml|properties)$")
CODE = re.compile(r"\.(go|java|kt|cs|ts|tsx|js|py|php|rs|rb)$")


def parse(repo):
    """Every function and call in the repository, as (kind, file, start, end, text)."""
    rules = [
        json.dumps({"id": f"{role}-{lang}", "language": lang, "rule": {"any": [{"kind": k} for k in kinds]}})
        for lang, pair in KINDS.items()
        for role, kinds in zip(("fn", "call"), pair, strict=True)
    ]
    cmd = ["ast-grep", "scan", "--inline-rules", "\n---\n".join(rules), "--json=stream", "."]
    done = subprocess.run(cmd, cwd=repo, capture_output=True, text=True)
    if done.returncode not in (0, 1) or (done.stderr and not done.stdout):
        sys.exit(f"ast-grep failed: {done.stderr[-500:]}")
    for row in done.stdout.splitlines():
        m = json.loads(row)
        if not SKIP.search(m["file"]):
            at = m["range"]["byteOffset"]
            yield m["ruleId"].split("-")[0], m["file"].removeprefix("./"), at["start"], at["end"], m["text"]


def callee(text):
    """`a.b(c).d(e)` -> `a.b().d`: what is called, without the arguments."""
    out, depth = [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        if depth == 0 and not ch.isspace():
            out.append(ch)
        if ch == ")":
            depth -= 1
            if depth == 0:
                out.append("()")
    return re.sub(r"\(\)$", "", "".join(out).split("{")[0]).replace("?.", ".").replace("->", ".").replace("!.", ".")


def function_name(text, before):
    if re.match(r"(async\s*)?(\([^()]*(\([^()]*\)[^()]*)*\)|\w+)\s*(:[^=]+)?=>", text):
        # an arrow function is named by the variable that holds it
        m = re.search(r"(\w+)\s*(?::[^=]+)?[:=]\s*$", before)
        return m[1] if m else ""
    head = re.sub(r"@\w+(\((?:[^()]|\([^()]*\))*\))?|^\s*\[[^\]]*\]", " ", text[:600])
    if m := re.search(r"\b(?:func(?:\s*\([^)]*\))?|def|fn|function|fun)\s+(?:self\.)?(\w+)", head):
        return m[1]
    if "=>" in head and (m := re.search(r"(\w+)\s*[:=]\s*(?:async\s*)?$", before)):
        return m[1]
    return m[1] if (m := re.search(r"(\w+)\s*\(", head)) else ""


class Function:
    def __init__(self, file, start, end, text, name):
        self.file, self.start, self.end, self.text, self.name, self.calls = file, start, end, text, name, []


class Code:
    def __init__(self, repo):
        self.raw, self.functions, calls = {}, collections.defaultdict(list), []
        for role, f, a, b, text in parse(repo):
            raw = self.raw.setdefault(f, (repo / f).read_bytes())
            if role == "fn":
                name = function_name(text, raw[max(0, a - 80) : a].decode(errors="ignore"))
                self.functions[f].append(Function(f, a, b, text, name))
            else:
                calls.append((f, a, b, text))
        for f, a, b, text in calls:
            inside = [x for x in self.functions[f] if x.start <= a and b <= x.end]
            if inside:  # belongs to the smallest function that has a name
                named = [x for x in inside if x.name] or inside
                min(named, key=lambda x: x.end - x.start).calls.append((b, a, callee(text), text))
        for group in self.functions.values():
            for x in group:
                x.calls.sort()
        self.rpcs, self.messages = {}, {}
        for p in repo.rglob("*.proto"):
            t = p.read_text(errors="ignore")
            for name, asks in re.findall(r"\brpc\s+(\w+)\s*\(\s*(?:stream\s+)?([\w.]+)", t):
                self.rpcs[name.lower()] = (name, asks)
            self.messages |= dict(re.findall(r"\bmessage\s+(\w+)\s*\{([^}]*)\}", t))

    def line(self, f, pos):
        return self.raw[f][:pos].count(b"\n") + 1


Effect = collections.namedtuple("Effect", "kind name write file start end text fn")


def has_body(fn):
    """False for an interface or partial method, which has nothing to follow."""
    text = re.sub(r"^\s*(\[[^\]]*\]\s*)+", "", fn.text)
    return bool(re.search(r"\{|=>" if fn.file.endswith((".cs", ".java")) else r"[{=:]|\bend\b", text))


def resolve(name, fn, local):
    """The service's own function behind a call, if there is exactly one. `CartGateway.get` means Cart.gateway.ts"""
    method, owner = name.split(".")[-1], name.rpartition(".")[0].split(".")[-1]
    hits = [x for x in local.get(method, []) if x is not fn]
    flat = re.sub(r"[^a-z0-9]", "", owner.lower())
    stems = [(re.sub(r"[^a-z0-9]", "", Path(x.file).stem.lower()), x) for x in hits]
    # `cartStore.get` may live in ValkeyCartStore.cs, so fall back to a file whose name ends the same way
    named = [x for s, x in stems if s == flat] or [x for s, x in stems if len(flat) > 4 and s.endswith(flat)]
    if named:
        return named[0] if len(named) == 1 else None
    return hits[0] if len(hits) == 1 and fn not in local.get(method, []) else None


def direct(code, fn, start, end, name, text, local):
    """What one call does outside the process, if anything."""
    method, owner = name.split(".")[-1], name.rpartition(".")[0].split(".")[-1]
    if method in local and (fn not in local[method] or resolve(name, fn, local)):
        return None  # the service's own wrapper: what matters is the call inside it
    last = method.lower()
    if (
        last in code.rpcs
        and "." in name
        and re.search(r"client|stub|service|catalog|svc", name.rsplit(".", 1)[0], re.I)
    ):
        rpc = code.rpcs[last][0]
        return Effect("gRPC", rpc, not READ.match(rpc), fn.file, start, end, text, fn)
    if QUEUE.search(name):
        return Effect("queue", "publish", True, fn.file, start, end, text, fn)
    if HTTP.search(name):
        # A POST can still be a read: believe the path, then the name of the function around it
        path = re.findall(r"[\"'`}]/([a-z][\w-]*)[\"'`?/]", fn.text)
        label = path[0] if path else fn.name
        plain = re.search(r"\.(get|getFor\w+|GetAsync)$", name, re.I)
        return Effect("HTTP", label, not (plain or READ.match(label)), fn.file, start, end, text, fn)
    if (
        CLIENT.search(owner)
        and fn.file.endswith((".java", ".kt", ".cs"))
        and owner[0].islower()
        and not re.match(
            r"(?i)builder|with|new|set|add|start|stop|close|get(Instance|Client|\w*(Value|Details)(Async)?$)", method
        )
    ):
        return Effect("client", method, not READ.match(method), fn.file, start, end, text, fn)
    return None


def effects(code, fn, local, seen=()):
    """In order: (the call in this function, what it ends up doing outside), following the service's own helpers."""
    out = []
    for end, start, name, text in fn.calls:
        if e := direct(code, fn, start, end, name, text, local):
            out.append(((start, end, name), e))
            continue
        target = resolve(name, fn, local)
        if target and target not in seen and len(seen) < 5:
            out += [((start, end, name), e) for _, e in effects(code, target, local, (*seen, fn))]
    return out


def stops_on_failure(fn, end):
    """Does a failure of this call end the function? Exceptions do, unless caught; Go and Rust need a return."""
    after = fn.text.encode()[end - fn.start :].decode(errors="ignore")
    if fn.file.endswith(".go"):
        m = re.match(r"\)?\s*(?:;[^{\n]*\{|\n\s*(?:\w+ := [^\n]*\n\s*)?if err != nil \{)", after)
        return bool(m and re.match(r"(?:(?!\n\t\}).)*?\breturn\b", after[m.end() :], re.S))
    handler = re.match(r"(?:(?!\btry\b).)*?\}\s*catch\b[^{]*(\{.*)", after, re.S)
    return not handler or bool(re.search(r"\bthrow\b", handler[1]))


def phrase(name):
    return re.sub(r"(?<=[a-z])(?=[A-Z])|[-_]", " ", name).lower()


def service_risks(code, service, files, limited):
    local = collections.defaultdict(list)
    fns = [x for f in files for x in code.functions.get(f, [])]
    for x in fns:
        if x.name and has_body(x):
            local[x.name].append(x)
    risks = []

    def whole(f):
        return code.raw[f].decode(errors="ignore")

    def add(rule, what, fix, f, pos, also=()):
        places = [f"{f}:{code.line(f, pos)}", *(f"{g}:{code.line(g, p)}" for g, p in also)]
        risks.append({"rule": rule, "service": service, "what": what, "fix": fix, "at": places})

    unlimited = {}
    for fn in fns:
        chain = effects(code, fn, local)
        for (start, end, name), e in chain:
            if e.fn is fn and e.kind != "queue":
                helper = " ".join(x.text for n in re.findall(r"(\w+)\(", name + "(") for x in local.get(n, [])[:1])
                if not limited and not LIMIT.search(fn.text + helper) and not HAS_DEFAULT.search(whole(fn.file)):
                    unlimited[(e.file, e.start)] = e
            before = fn.text.encode()[: start - fn.start].decode(errors="ignore")
            if e.write and re.search(r"(^|\n)\s*_\s*(,\s*_\s*)?=\s*$", before):
                add(
                    "ignored-failure",
                    f'If "{phrase(e.name)}" fails, nobody is told and the work carries on as if it succeeded',
                    "Retry it, or record the failure",
                    fn.file,
                    start,
                )
        calls = list(dict.fromkeys(c for c, _ in chain))
        sent = next(((c, e) for c, e in chain if e.write), None)
        if (
            sent
            and re.match(r"(?:\s*@\w+(?:\([^)]*\))?)*?\s*@Transactional\b", fn.text)
            and not OUTBOX.search(whole(fn.file))
        ):
            add(
                "saved-and-sent",
                f'"{phrase(sent[1].name)}" is sent before the database save is final. If the save then fails, '
                "other services act on something that was never saved",
                "Send only after the save commits, for example through an outbox table",
                fn.file,
                sent[0][0],
            )
        does = {c: [e for d, e in chain if d == c] for c in calls}
        for i, c in enumerate(calls):
            paid = next((e for e in does[c] if e.write and MONEY.match(e.name)), None)
            later = [d for d in calls[i + 1 :] if any(e.write for e in does[d]) and stops_on_failure(fn, d[1])]
            if not paid or UNDO.search(fn.text):
                continue
            for d in later:
                step = phrase(next(e for e in does[d] if e.write).name)
                add(
                    "paid-then-failed",
                    f'If "{step}" fails after "{phrase(paid.name)}" succeeds, '
                    "the customer has paid and gets an error, and nothing gives the money back",
                    "Refund, or finish the order later, when a step after payment fails",
                    fn.file,
                    c[0],
                    [(fn.file, d[0])],
                )
    for fn in fns:
        for end, start, name, text in fn.calls:
            e = direct(code, fn, start, end, name, text, local)
            if e and e.write and MONEY.match(e.name):
                asks = code.rpcs.get(e.name.lower(), ("", ""))[1].split(".")[-1]
                if not KEY.search(text + code.messages.get(asks, "")):
                    add(
                        "repeat-charges",
                        f'Sending "{phrase(e.name)}" twice charges twice: nothing in the request marks a repeat',
                        "Send a key for each order, and charge each key once",
                        fn.file,
                        start,
                    )
    if unlimited:
        first, *rest = sorted(unlimited.values(), key=lambda e: (not e.write, e.file, e.start))
        names = list(dict.fromkeys(phrase(e.name) for e in (first, *rest)))
        add(
            "no-time-limit",
            f"No time limit is set on {len(unlimited)} calls to other services ({', '.join(names[:5])}"
            f"{', ...' if len(names) > 5 else ''}), so one that hangs holds up this service too",
            "Set a time limit on each call",
            first.file,
            first.start,
            [(e.file, e.start) for e in rest],
        )
        risks[-1]["calls"] = {e.name: f"{e.file}:{code.line(e.file, e.start)}" for e in (first, *rest)}
    return risks


def setting_risks(text_of, service, files):
    out = []
    checks = (
        (
            "unconfirmed-messages",
            WEAK_ACK,
            "Messages are sent without waiting for the queue to confirm them, so an outage loses them silently",
            "Wait for confirmation (acks=all) and retry",
        ),
        (
            "messages-marked-done-early",
            AUTO_COMMIT,
            "Messages are marked as done on a timer, even if handling them failed, so a failed one is never retried",
            "Mark a message as done only after its work is saved",
        ),
    )
    for f in files:
        text = text_of(f)
        for rule, pattern, what, fix in checks:
            for m in pattern.finditer(text):
                start = text.rfind("\n", 0, m.start()) + 1
                if not text[start : m.start()].lstrip().startswith(("//", "#", "*")):
                    out.append(
                        {
                            "rule": rule,
                            "service": service,
                            "what": what,
                            "fix": fix,
                            "at": [f"{f}:{text[: m.start()].count(chr(10)) + 1}"],
                        }
                    )
    return out


ORDER = [
    "paid-then-failed",
    "repeat-charges",
    "saved-and-sent",
    "unconfirmed-messages",
    "messages-marked-done-early",
    "ignored-failure",
    "no-time-limit",
]
TITLES = {
    "paid-then-failed": "Paid, but no order",
    "repeat-charges": "Charged twice",
    "saved-and-sent": "Told others, then lost it",
    "unconfirmed-messages": "Messages lost in an outage",
    "messages-marked-done-early": "Failed messages never retried",
    "ignored-failure": "Failure nobody sees",
    "no-time-limit": "One slow service holds up others",
}


def find_services(files):
    """Without a service map: every folder with its own build file, except those that only hold other ones."""
    folders = {str(Path(f).parent) for f in files if BUILD.search(f) and not SKIP.search(f)}
    nested = {a for a in folders for b in folders if a != b and (a == "." or b.startswith(a + "/"))}
    return {(Path(f).parent if Path(f).name == "src" else Path(f)).name: f for f in sorted(folders - nested)} or {
        "app": "."
    }


def outside(repo, services):
    """{service: {call: where}}: everything each service asks of something outside itself."""
    code, out = Code(repo), {}
    for name, folder in services.items():
        fns = [x for f, all_ in code.functions.items() for x in all_
               if not HAS_DEFAULT.search(code.raw[f].decode(errors="ignore"))  # never judged, so never "fixed"
               and (folder in ("", ".") or f.startswith(folder.rstrip("/") + "/"))]
        local = collections.defaultdict(list)
        for x in fns:
            if x.name and has_body(x):
                local[x.name].append(x)
        made = (direct(code, x, start, end, call, text, local) for x in fns for end, start, call, text in x.calls)
        out[name] = {e.name: f"{e.file}:{code.line(e.file, e.start)}" for e in made if e}
    return out


def scan(repo, services=None, actions=None):
    """services: {name: folder}. actions: {name: [what customers lose if it stops]}, for ranking."""
    files = subprocess.run(
        ["git", "-C", repo, "ls-files", "-z"], check=True, capture_output=True, text=True
    ).stdout.split("\0")
    services = services or find_services(files)
    files = [f for f in files if (CODE.search(f) or CONFIG.search(f)) and not SKIP.search(f) and (repo / f).is_file()]
    code, risks, actions = Code(repo), [], actions or {}
    for name, folder in services.items():
        mine = [f for f in files if folder in ("", ".") or f.startswith(folder.rstrip("/") + "/")]
        limited = any(SET_ELSEWHERE.search((repo / f).read_text(errors="ignore")) for f in mine)
        risks += service_risks(code, name, mine, limited)
        risks += setting_risks(lambda f: (repo / f).read_text(errors="ignore"), name, mine)
    import decisions

    for r in risks:
        f, _, line = r["at"][0].rpartition(":")
        why = decisions.written_reason((repo / f).read_text(errors="ignore").splitlines(), int(line))
        r["why"] = {"text": why["text"], "at": f"{f}:{why['line']}"} if why else None
        r["customer_actions"] = actions.get(r["service"], [])
    risks.sort(key=lambda r: (ORDER.index(r["rule"]), -len(r["customer_actions"]), r["service"], r["at"]))
    return risks, len(files), len(services)


def purpose(r, link):
    """A comment with a reason means someone chose this. No comment means nobody can tell, not that it was a slip."""
    if not r["why"]:
        return "Reason not recorded"
    return f"Yes: \"{r['why']['text'].replace('|', '/')}\" {link(r['why']['at'])}"


def page(risks, link, counted):
    top = [r for r in risks if r["rule"] != "no-time-limit"]
    slow = [r for r in risks if r["rule"] == "no-time-limit"]
    L = [
        "# What could go wrong",
        "",
        "Found by reading the code, by fixed rules. Nothing was run, so treat each as likely, not proven.",
        "",
    ]
    L += [f"{counted}.", "", "## Lost money, orders or data", ""]
    if top:
        L += ["| Risk | Service | What happens | Chosen on purpose? | Fix | Where |"]
        L += ["| --- | --- | --- | --- | --- | --- |"]
        L += [
            f"| {TITLES[r['rule']]} | {r['service']} | {r['what']} | {purpose(r, link)} | {r['fix']} "
            f"| {', '.join(map(link, r['at']))} |"
            for r in top
        ]
    else:
        L += ["None found by these rules."]
    L += ["", "## Slow services that hold up others", ""]
    if slow:
        L += [
            "| Service | Calls with no time limit | Customer actions that need it | First place |",
            "| --- | --- | --- | --- |",
        ]
        L += [
            f"| {r['service']} | {len(r['at'])} | {len(r['customer_actions'])} | {link(r['at'][0])} |"
            for r in sorted(slow, key=lambda r: (-len(r["customer_actions"]), -len(r["at"])))
        ]
    else:
        L += ["None found by these rules."]
    return "\n".join([*L, "", "A clean result means these rules found nothing, not that nothing is wrong.", ""])


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    repo, out, start = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), time.monotonic()
    out.mkdir(parents=True, exist_ok=True)
    services, actions, found = None, {}, out / "service-map.json"
    if found.exists():
        m = json.loads(found.read_text())
        services = {n: e["src"] for n, e in m["services"].items() if e["src"]}
        actions = {p["down"]: p["shopper_actions_broken"] for p in m.get("predictions", [])}
    risks, files, count = scan(repo, services, actions)

    def git(*a):
        return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True).stdout.strip()

    commit, origin = git("rev-parse", "HEAD"), git("remote", "get-url", "origin").removesuffix(".git")

    def link(at):
        f, _, n = at.rpartition(":")
        return (
            f"[{f.split('/')[-1]}:{n}]({origin}/blob/{commit}/{f}#L{n})" if origin.startswith("https://") else f"`{at}`"
        )

    (out / "what-could-go-wrong.json").write_text(json.dumps({"commit": commit, "risks": risks}, indent=1) + "\n")
    (out / "what-could-go-wrong.md").write_text(page(risks, link, f"{count} services, {files} files"))
    print(
        f"{len(risks)} risks in {count} services, {files} files, {time.monotonic() - start:.1f}s -> {out}"
    )


if __name__ == "__main__":
    main()
