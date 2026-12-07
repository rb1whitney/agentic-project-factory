#!/usr/bin/env python3
"""Deterministic gate for presentation-architect artifacts.

Usage:
  validate_storyboard.py [--profile default|silver-slate] <storyboard.yaml>
  validate_storyboard.py [--profile default|silver-slate] --brief <narrative-brief.yaml>

Exit 0 = pass, 1 = defects found (listed one per line), 2 = unreadable input.
Heuristics only: a pass does not replace the human narrative review.
"""

import re
import sys
from pathlib import Path

import yaml

MAX_YAML_BYTES = 2 * 1024 * 1024
STATUSES = {"SOURCED", "DERIVED", "UNKNOWN", "CONFLICTED"}
STRUCTURES = {
    "sparkline", "explainer", "pitch", "hook-meat-payoff", "scqa",
    "heros-journey", "a-la-carte", "diagram-centric", "custom",
}
MAX_TITLE_WORDS = 15
MIN_TITLE_WORDS = 5
SILVER_MAX_TITLE_WORDS = 8
SILVER_MIN_TITLE_WORDS = 3
MAX_TAKEAWAYS = 3
BANNED_WORDS = re.compile(
    r"\b(leverage|robust|seamless|synergy|transformative|unlock|holistic|tour de force)\b",
    re.IGNORECASE,
)
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
SECRET_RE = re.compile(
    r"(-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})\b|"
    r"\bAIza[0-9A-Za-z_\-]{35}\b|\bGOCSPX-[0-9A-Za-z_\-]{20,}\b|\bsk-ant-[A-Za-z0-9_\-]{20,}\b)"
)
UNSAFE_PRINT_RE = re.compile(
    r"\x1b\[[0-9;]*[A-Za-z]|[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]"
)
ASSERTION_HINT = re.compile(
    r"\b(is|are|was|were|can|cannot|does|do|did|will|would|should|must|"
    r"makes?|lets?|keeps?|costs?|cuts?|drops?|beats?|needs?|fails?|"
    r"turns?|becomes?|became|ends?|stops?|enables?|prevents?|replaces?|"
    r"scores?|gates?|compiles?|collapses?|forbids?|decides?|hides?|"
    r"shows?|proves?|removes?|avoids?|requires?|ships?|reads?)\b",
    re.IGNORECASE,
)


def _clean(val: object) -> str:
    return UNSAFE_PRINT_RE.sub("", str(val or ""))


def _load(path: str) -> dict | list:
    p = Path(path)
    try:
        size = p.stat().st_size
        if size > MAX_YAML_BYTES:
            print(f"UNREADABLE | {_clean(path)} | exceeds {MAX_YAML_BYTES} bytes")
            sys.exit(2)
        return yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        print(f"UNREADABLE | {_clean(path)} | {_clean(exc)}")
        sys.exit(2)


def _check_text_hygiene(text: str, tag: str, field: str, profile: str, defects: list[str]) -> None:
    if EMOJI_RE.search(text):
        defects.append(f"{tag} | emoji prohibited in {field}")
    if SECRET_RE.search(text):
        defects.append(f"{tag} | secret pattern detected in {field}")
    if profile == "silver-slate":
        match = BANNED_WORDS.search(text)
        if match:
            defects.append(f"{tag} | banned consultant word '{_clean(match.group(0))}' in {field}")


def _check_source_path(source: str, tag: str, defects: list[str]) -> None:
    if ".." in source or source.startswith("/") or "\\" in source:
        defects.append(f"{tag} | unsafe evidence source path '{_clean(source)}'")


def check_storyboard(data, profile: str = "default") -> list[str]:
    defects: list[str] = []
    slides = data.get("storyboard") if isinstance(data, dict) else data
    if not isinstance(slides, list) or not slides:
        return ["storyboard | missing or empty list under 'storyboard'"]
    seen_numbers = set()
    min_w = SILVER_MIN_TITLE_WORDS if profile == "silver-slate" else MIN_TITLE_WORDS
    max_w = SILVER_MAX_TITLE_WORDS if profile == "silver-slate" else MAX_TITLE_WORDS
    for idx, s in enumerate(slides, 1):
        if not isinstance(s, dict):
            defects.append(f"slide {idx} | entry must be a mapping")
            continue
        num = s.get("slide")
        tag = f"slide {_clean(num if num is not None else idx)}"
        if num is not None and not isinstance(num, (int, str)):
            defects.append(f"{tag} | slide number must be int or str")
        elif num in seen_numbers:
            defects.append(f"{tag} | duplicate slide number")
        elif num is not None:
            seen_numbers.add(num)
        title = str(s.get("title") or "").strip() if isinstance(s.get("title"), str) else ""
        words = len(title.split())
        if not title:
            defects.append(f"{tag} | empty title")
        else:
            if words < min_w:
                defects.append(f"{tag} | title is {words} words; min {min_w} for {profile}: '{_clean(title)}'")
            if words > max_w:
                defects.append(f"{tag} | title is {words} words; limit {max_w} for {profile}")
            if profile != "silver-slate" and words >= min_w and not ASSERTION_HINT.search(title):
                defects.append(f"{tag} | no assertion verb detected; review title: '{_clean(title)}'")
            _check_text_hygiene(title, tag, "title", profile, defects)
        for key in ("purpose", "narrative_beat", "audience_question", "visual_thesis"):
            val = str(s.get(key) or "").strip() if s.get(key) is not None else ""
            if not val:
                defects.append(f"{tag} | missing {key}")
            else:
                _check_text_hygiene(val, tag, key, profile, defects)
        if profile == "silver-slate":
            notes = str(s.get("speaker_notes") or "").strip() if s.get("speaker_notes") is not None else ""
            if not notes:
                defects.append(f"{tag} | missing speaker_notes (required in silver-slate)")
            else:
                _check_text_hygiene(notes, tag, "speaker_notes", profile, defects)
        thesis = str(s.get("visual_thesis") or "")
        if re.fullmatch(r"\s*(cover|title|bullets?|two[- ]column|card grid|layout)\s*", thesis, re.I):
            defects.append(f"{tag} | visual_thesis is a layout name, not a claim about what to see")
        evs = s.get("evidence") or []
        if not isinstance(evs, list):
            defects.append(f"{tag} | evidence must be a list")
            continue
        for ev in evs:
            if not isinstance(ev, dict):
                defects.append(f"{tag} | evidence entry must be a mapping")
                continue
            status = ev.get("status")
            if status not in STATUSES:
                defects.append(f"{tag} | evidence status '{_clean(status)}' not in {sorted(STATUSES)}")
            if isinstance(ev.get("source"), str):
                _check_source_path(ev["source"], tag, defects)
    return defects


def check_brief(data, profile: str = "default") -> list[str]:
    defects: list[str] = []
    if not isinstance(data, dict):
        return ["brief | root must be a mapping"]
    big_idea = data.get("big_idea") if isinstance(data.get("big_idea"), dict) else {}
    sentence = str(big_idea.get("sentence") or "").strip()
    if not sentence:
        defects.append("big_idea.sentence | empty")
    else:
        if len(sentence.split()) > 45:
            defects.append(f"big_idea.sentence | {len(sentence.split())} words; not speakable in one breath (limit 45)")
        _check_text_hygiene(sentence, "big_idea", "sentence", profile, defects)
    for part in ("point_of_view", "stakes"):
        val = str(big_idea.get(part) or "").strip()
        if not val:
            defects.append(f"big_idea.{part} | empty")
        else:
            _check_text_hygiene(val, "big_idea", part, profile, defects)
    audience = data.get("audience") if isinstance(data.get("audience"), dict) else {}
    if not str(audience.get("persona_name") or "").strip():
        defects.append("audience.persona_name | empty (name the persona)")
    takeaways = audience.get("takeaways") if isinstance(audience.get("takeaways"), list) else []
    if len(takeaways) > MAX_TAKEAWAYS:
        defects.append(f"audience.takeaways | {len(takeaways)} items; cap {MAX_TAKEAWAYS}")
    if not takeaways:
        defects.append("audience.takeaways | empty")
    story = data.get("story") if isinstance(data.get("story"), dict) else {}
    structure = str(story.get("structure") or "").strip().lower()
    if structure not in STRUCTURES:
        defects.append(f"story.structure | '{_clean(structure)}' not in {sorted(STRUCTURES)}")
    if not str(story.get("rationale") or "").strip():
        defects.append("story.rationale | empty (why this structure fits)")
    beats = story.get("beats")
    if not beats:
        defects.append("story.beats | empty")
    elif isinstance(beats, list):
        for i, b in enumerate(beats):
            _check_text_hygiene(str(b), "story", f"beats[{i}]", profile, defects)
    if profile == "silver-slate":
        acts = story.get("acts")
        if not isinstance(acts, list) or len(acts) != 3:
            defects.append("story.acts | expected list of 3 acts for silver-slate")
        else:
            for i, a in enumerate(acts):
                _check_text_hygiene(str(a), "story", f"acts[{i}]", profile, defects)
        turn = str(story.get("turn") or "").strip()
        if not turn:
            defects.append("story.turn | empty (required for silver-slate)")
        else:
            _check_text_hygiene(turn, "story", "turn", profile, defects)
    evs = data.get("evidence") or []
    if isinstance(evs, list):
        for ev in evs:
            if not isinstance(ev, dict):
                defects.append("evidence | entry must be a mapping")
                continue
            eid = _clean(ev.get("id", "?"))
            status = ev.get("status")
            if status not in STATUSES:
                defects.append(f"evidence {eid} | status '{_clean(status)}' invalid")
            if status == "UNKNOWN" and not re.search(r"\[.*\]", str(ev.get("claim", ""))):
                defects.append(f"evidence {eid} | UNKNOWN claim must carry a [bracketed] placeholder")
            if status == "DERIVED" and not str(ev.get("reasoning") or "").strip():
                defects.append(f"evidence {eid} | DERIVED needs visible arithmetic in 'reasoning'")
            if status == "SOURCED":
                src = str(ev.get("source") or "").strip()
                if not src:
                    defects.append(f"evidence {eid} | SOURCED needs 'source'")
                else:
                    _check_source_path(src, f"evidence {eid}", defects)
    objs = data.get("objections")
    if not objs:
        defects.append("objections | empty; every recommendation needs its strongest objection")
    elif isinstance(objs, list):
        for i, o in enumerate(objs):
            _check_text_hygiene(str(o), "objections", f"[{i}]", profile, defects)
    return defects


def main(argv: list[str]) -> int:
    brief_mode = "--brief" in argv
    profile = "default"
    args: list[str] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--brief":
            i += 1
        elif argv[i] == "--profile" and i + 1 < len(argv):
            profile = argv[i + 1]
            i += 2
        else:
            args.append(argv[i])
            i += 1
    if profile not in ("default", "silver-slate") or len(args) != 1:
        print(__doc__)
        return 2
    data = _load(args[0])
    defects = check_brief(data, profile) if brief_mode else check_storyboard(data, profile)
    kind = f"{profile} {'brief' if brief_mode else 'storyboard'}"
    if defects:
        print(f"FAIL | {kind} | {len(defects)} defect(s)")
        for d in defects:
            print(f"  {_clean(d)}")
        return 1
    print(f"PASS | {kind} | heuristics clear (human narrative review still required)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
