---
name: skill-proof-ledger
description: Maintain and verify an in-flight, hash-chained proof ledger (<topic>.proof.jsonl) for swarm and solo PRs. Unsigned by default; supports opt-in HMAC signing via --sign-proof when board.key is configured. Use when verifying claims as work progresses, checking red-to-green receipts, or generating a PR proof table with a ledger root hash.
---

# skill-proof-ledger

In-flight, append-only hash-chained proof ledger (`<topic>.proof.jsonl`, mode `0600`, `O_NOFOLLOW`, `flock`-locked). Records tool-observed facts *as work happens* to make post-hoc edits detectable.

## Mode Selection

- **Default (unsigned):** SHA-256 `prev_hash` + `hash` chain stored in `env.state_dir()`. Zero key setup. Detects accidental truncation, edits, and reordering; does not stop a same-UID process from rewriting the entire file.
- **Opt-in signing (`--sign-proof`):** Derives a topic-bound key `hmac(board_key, "agent-comm-proof:v1:" + topic, sha256)` via `comm.board_key(root)` and attaches `hmac-sha256:...` signatures. Genesis record stores `mode: "signed"`. Fails loudly if `--sign-proof` or `--require-sig` is used without a key. Rejects mixed signed/unsigned chains and empty ledgers.

## Workflow (Pseudocode)

```text
1. START_AND_PLAN (lock context before editing)
   - Swarm appends `phase="start"` (base_sha, repos, dirty_base) and `phase="approve"`.
   - `phase="plan"` records `plan_id`, `plan_sha256`, `problem_sha256`, `base_sha`, `objections`.

2. RECORD_BASELINE (red receipt)
   - Run baseline check before editing (`stage="baseline"`, `attempt=0`).
   - `phase="check"` records `repo`, `cmd`, `exit`, and in-memory `log_sha256`.
   - `phase="check_before"` records baseline exit (or `outcome="no_check"` when `--no-check`).

3. BUILD_AND_CHECK (causal binding)
   - Capture `pre_check_diff_sha256` BEFORE running checks (`phase="diff"`).
   - Run checks binding `diff_sha256=pre_check_diff_sha256` into `phase="check"`.
   - Log `phase="diff_mutated"` if check execution altered tracked files.
   - Log `phase="scope_violation"` on parallel out-of-scope edits.
   - Log `phase="review"` with `verdict`, `diff_sha256`, and `requirements[]` (`met`/`text`).
   - Log `phase="review_invalidated"` if files changed during review.
   - Log `phase="done"` (per-repo `base` + `diff_sha256`) and `phase="apply"` (incl. `anyway`).

4. VERIFY_AND_EXPLAIN (single-read, read-only)
   - Swarm: `python3 -B <swarm-bridge>/core/swarm.py proof <topic> [--require-sig] [--expect-root <sha256>] [--json] [--verify-only]`
   - Solo CLI:
     - `python3 -B <swarm-bridge>/core/proof.py append <ledger.proof.jsonl> --phase check --actor solo --repo <name> --cmd "<cmd>" --exit <code> [--log <path>] [--diff-sha256 <hex>] [--topic <topic>] [--sign-root <board_root>]`
     - `python3 -B <swarm-bridge>/core/proof.py verify <ledger.proof.jsonl> [--topic <topic>] [--sign-root <board_root>] [--require-sig] [--expect-root <sha256>]`
     - `python3 -B <swarm-bridge>/core/proof.py explain <ledger.proof.jsonl> [--topic <topic>] [--sign-root <board_root>] [--require-sig] [--expect-root <sha256>] [--json]`
     - A signed ledger needs the same `--sign-root` and `--topic` to verify as it had when it was written.
   - Verifies seq (strict int), ts/phase/actor, topic, prev_hash, hash, optional HMAC sig,
     and non-empty ledger. Returns non-zero and `Root: none` on any error.
   - Output sanitizes all cells, root, and errors against ANSI/OSC/bidi/Markdown injection.

5. HANDOFF_TO_PR
   - Paste the rendered proof table + `Root: <sha256>` hash into the PR description.
   - Pin the root hash with `--expect-root <sha256>` to detect tail truncation later.
   - List all baseline failures and unverified paths explicitly under Gaps.
```

## Threat-Model Limits & Guardrails

- Never edit or truncate `<topic>.proof.jsonl` manually; append new events instead.
- A same-UID local agent with shell access can read `board.key` and rewrite `.proof.jsonl` unless isolated by OS/sandbox boundaries.
- Do not rely on mutable `state.json` alone to enforce signing; pass `--require-sig` (and `--expect-root` when pinned).
- Local HMAC signing proves writer possession of `board.key` only; CI re-execution from the PR head SHA remains the authoritative merge gate.
