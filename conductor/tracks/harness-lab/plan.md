# Plan: harness-lab
Mode (2026-12-12): agy implements all packages; owner reviews, then deep-dives with Claude Code.
- [x] 01 ReAct loop: loop.py green against test_loop.py; REVIEW.md
- [x] 02 Pi trace: shallow read-only clone, TRACE.md with file:line anchors, discrepancies vs cached facts; REVIEW.md
- [x] 03 Load generator vs local fake streaming server (TTFT/ITL/e2e vs concurrency); REVIEW.md
- [x] 04 Roofline calculator + tests; REVIEW.md
- [x] 05 Agent tracer + tests; REVIEW.md
- [x] 06 RAG versioning & tables: BM25/RRF, doc versioning, table-aware chunking, rag-course notes; REVIEW.md
- [x] 07 Evals, F1 & judge calibration: ~2% rare-class Macro F1, bias & kappa harness; REVIEW.md
- [x] 08 Sampling & confidence gating: temperature, top-p, penalty, entropy/logprobs, act/recommend gate; REVIEW.md
- [x] 09 Queue & KV-cache autoscaling: CPU HPA vs queue/KV simulator, KEDA example YAML; REVIEW.md
- [ ] Owner review + deep-dive/instrumentation sessions (Claude Code)
## DREAM (packages 10-14, spec: projects/harness-lab/docs/DREAM_HANDOFF.md)
- [ ] 10 Session parsers (Claude, agy, Pi, Gemini CLI) + synthetic fixtures
- [ ] 11 Facts (code) + summaries (local Ollama) + consistency check + injection fixture
- [ ] 12 Memory index in 06 KB + read-only MCP (kb_search filters, session_facts, track_brief) + stats
- [ ] 13 Dream: clustering, recurring corrections, contradictions, harness x model, engagement, proposals
- [ ] 14 Static agent board
- [ ] Owner-approved first real run (7 days, one harness)
