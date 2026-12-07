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
# Verbs/linking words an assertion title usually carries; topic labels rarely do.
ASSERTION_HINT = re.compile(
    r"\b(is|are|was|were|can|cannot|does|do|did|will|would|should|must|"
    r"makes?|lets?|keeps?|costs?|cuts?|drops?|beats?|needs?|fails?|"
    r"turns?|becomes?|became|ends?|stops?|enables?|prevents?|replaces?|"
    r"scores?|gates?|compiles?|collapses?|forbids?|decides?|hides?|"
    r"shows?|proves?|removes?|avoids?|requires?|ships?|reads?)\b",
    re.IGNORECASE,
)


def _load(path: str) -> dict | list:
    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        print(f"UNREADABLE | {path} | {exc}")
        sys.exit(2)


def _check_banned(text: str, tag: str, field: str, defects: list[str]) -> None:
    match = BANNED_WORDS.search(text or "")
    if match:
        defects.append(f"{tag} | banned consultant word '{match.group(0)}' in {field}")


def check_storyboard(data, profile: str = "default") -> list[str]:
    defects: list[str] = []
    slides = data.get("storyboard") if isinstance(data, dict) else data
    if not isinstance(slides, list) or not slides:
        return ["storyboard | missing or empty list under 'storyboard'"]
    seen_numbers = set()
    min_w = SILVER_MIN_TITLE_WORDS if profile == "silver-slate" else MIN_TITLE_WORDS
    max_w = SILVER_MAX_TITLE_WORDS if profile == "silver-slate" else MAX_TITLE_WORDS
    for idx, s in enumerate(slides, 1):
        tag = f"slide {s.get('slide', idx)}"
        num = s.get("slide")
        if num in seen_numbers:
            defects.append(f"{tag} | duplicate slide number")
        seen_numbers.add(num)
        title = (s.get("title") or "").strip()
        words = len(title.split())
        if not title:
            defects.append(f"{tag} | empty title")
        else:
            if words < min_w:
                defects.append(f"{tag} | title is {words} words; min {min_w} for {profile}: '{title}'")
            if words > max_w:
                defects.append(f"{tag} | title is {words} words; limit {max_w} for {profile}")
            if profile != "silver-slate" and words >= min_w and not ASSERTION_HINT.search(title):
                defects.append(f"{tag} | no assertion verb detected; review title: '{title}'")
            if profile == "silver-slate":
                _check_banned(title, tag, "title", defects)
        for key in ("purpose", "narrative_beat", "audience_question", "visual_thesis"):
            if not str(s.get(key) or "").strip():
                defects.append(f"{tag} | missing {key}")
            elif profile == "silver-slate":
                _check_banned(str(s.get(key)), tag, key, defects)
        if profile == "silver-slate":
            if not str(s.get("speaker_notes") or "").strip():
                defects.append(f"{tag} | missing speaker_notes (required in silver-slate)")
            _check_banned(str(s.get("speaker_notes") or ""), tag, "speaker_notes", defects)
        thesis = str(s.get("visual_thesis") or "")
        if re.fullmatch(r"\s*(cover|title|bullets?|two[- ]column|card grid|layout)\s*", thesis, re.I):
            defects.append(f"{tag} | visual_thesis is a layout name, not a claim about what to see")
        for ev in s.get("evidence") or []:
            status = ev.get("status") if isinstance(ev, dict) else None
            if isinstance(ev, dict) and status not in STATUSES:
                defects.append(f"{tag} | evidence status '{status}' not in {sorted(STATUSES)}")
    return defects


def check_brief(data, profile: str = "default") -> list[str]:
    defects: list[str] = []
    if not isinstance(data, dict):
        return ["brief | root must be a mapping"]
    sentence = ((data.get("big_idea") or {}).get("sentence") or "").strip()
    if profile == "silver-slate":
        _check_banned(sentence, "big_idea", "sentence", defects)
        acts = (data.get("story") or {}).get("acts") or []
        if len(acts) != 3:
            defects.append(f"story.acts | expected 3 acts for silver-slate, got {len(acts)}")
        if not str((data.get("story") or {}).get("turn") or "").strip():
            defects.append("story.turn | empty (required for silver-slate)")
    if not sentence:
        defects.append("big_idea.sentence | empty")
    elif len(sentence.split()) > 45:
        defects.append(f"big_idea.sentence | {len(sentence.split())} words; not speakable in one breath (limit 45)")
    for part in ("point_of_view", "stakes"):
        if not ((data.get("big_idea") or {}).get(part) or "").strip():
            defects.append(f"big_idea.{part} | empty")
    audience = data.get("audience") or {}
    if not (audience.get("persona_name") or "").strip():
        defects.append("audience.persona_name | empty (name the persona)")
    takeaways = audience.get("takeaways") or []
    if len(takeaways) > MAX_TAKEAWAYS:
        defects.append(f"audience.takeaways | {len(takeaways)} items; cap {MAX_TAKEAWAYS}")
    if not takeaways:
        defects.append("audience.takeaways | empty")
    story = data.get("story") or {}
    structure = (story.get("structure") or "").strip().lower()
    if structure not in STRUCTURES:
        defects.append(f"story.structure | '{structure}' not in {sorted(STRUCTURES)}")
    if not (story.get("rationale") or "").strip():
        defects.append("story.rationale | empty (why this structure fits)")
    if not story.get("beats"):
        defects.append("story.beats | empty")
    for ev in data.get("evidence") or []:
        status = ev.get("status")
        if status not in STATUSES:
            defects.append(f"evidence {ev.get('id', '?')} | status '{status}' invalid")
        if status == "UNKNOWN" and not re.search(r"\[.*\]", str(ev.get("claim", ""))):
            defects.append(f"evidence {ev.get('id', '?')} | UNKNOWN claim must carry a [bracketed] placeholder")
        if status == "DERIVED" and not str(ev.get("reasoning") or "").strip():
            defects.append(f"evidence {ev.get('id', '?')} | DERIVED needs visible arithmetic in 'reasoning'")
        if status == "SOURCED" and not str(ev.get("source") or "").strip():
            defects.append(f"evidence {ev.get('id', '?')} | SOURCED needs 'source'")
    if not data.get("objections"):
        defects.append("objections | empty; every recommendation needs its strongest objection")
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
    kind = f"{profile} { 'brief' if brief_mode else 'storyboard' }"
    if defects:
        print(f"FAIL | {kind} | {len(defects)} defect(s)")
        for d in defects:
            print(f"  {d}")
        return 1
    print(f"PASS | {kind} | heuristics clear (human narrative review still required)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
