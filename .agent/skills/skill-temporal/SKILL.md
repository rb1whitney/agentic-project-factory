---
name: skill-temporal
description: Operate the ephemeral Temporal fleet on GKE Autopilot via temporal_fleet.py. Use when checking Temporal cluster health, pods, PodMonitoring, :9090/:9091 Prometheus metrics, port-forwarding the Web UI (:8233), running smoke workflows, wrapping workflow list/describe/query/update/cancel/history commands, or printing up/down managed-cloud-infra Terraform and Helm toggle commands.
---
# Temporal Fleet Operations (`skill-temporal`)

<!-- SAP_BUNDLE_START -->
> **SaP Substituted Bundle**: `invoke(...)` is structural pseudocode notation in this skill document, not an executable shell binary. Emit the concrete CLI/script commands in **Action Templates** first.

## 1. Action Templates (Concrete How — Read First)
```bash
# [κ: temporal-fleet-lifecycle] parent=skill-temporal required_inputs=['namespace', 'workflow_id']
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} status | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} inventory | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} metrics | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} smoke --workflow-id {workflow_id} | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} workflow list --limit 20 | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} workflow describe -w {workflow_id} | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} up --repo-dir {repo_dir} | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py --namespace {namespace} down --repo-dir {repo_dir} --include-infra | bin/rtk
```

## 2. Procedural Skeleton (Where Calls Fit)
```text
PROCEDURE run_skill_temporal_workflow(namespace, workflow_id):
  1. PRE-CHECK: kubectl context verified for target namespace; confirm precondition: explicit USER approval required before running printed down or destroy teardown commands
  2. result <- invoke(temporal-fleet-lifecycle, {namespace: "<namespace>", workflow_id: "<workflow_id>"})
  3. POST-CHECK: smoke workflow terminated cleanly after verification; up and down print commands only with no silent apply or destroy
  4. RETURN {Location, Problem, Fix, outputs: ['cluster_health', 'metrics_status', 'workflow_status']}
```

## 3. Inlined Child Contracts (Abstract Guarantees)
- **`κ: temporal-fleet-lifecycle`**
  - `trigger`: Operate ephemeral Temporal fleet on GKE Autopilot via temporal_fleet.py status metrics smoke workflow list describe query update cancel history ui up down
  - `inputs`: required `['namespace', 'workflow_id']`, optional `['kubeconfig', 'context', 'address', 'mode', 'task_queue', 'repo_dir']`
  - `outputs`: `['cluster_health', 'metrics_status', 'workflow_status']`
  - `preconditions`: kubectl context verified for target namespace; confirm precondition: explicit USER approval required before running printed down or destroy teardown commands
  - `postconditions`: smoke workflow terminated cleanly after verification; up and down print commands only with no silent apply or destroy
  - `side_effects`: filesystem=none (up/down print commands only), network=read-only K8s API/port-forward and Temporal CLI queries; smoke starts and terminates synthetic workflow; destructive down/destroy requires confirm precondition
<!-- SAP_BUNDLE_END -->

## Operating Contract & Guardrails

`scripts/temporal_fleet.py` (Python 3 stdlib only) is the deterministic CLI for operating the ephemeral Temporal fleet (`temporal` namespace on GKE Autopilot).

- **Read-Only Default:** `status`, `metrics`, and `workflow list|describe|history` perform read-only cluster checks.
- **No Approval-Skipping Flags:** Never emit or execute approval-skipping flags or unreviewed apply/destroy commands.
- **Confirm Precondition on Destructive Actions:** `down` (and any printed teardown/destroy command) requires explicit **USER confirmation** after reviewing the saved plan and verifying a non-prod context before execution. `temporal_fleet.py up` and `temporal_fleet.py down` only print commands; they never invoke Terraform apply or destroy.
- **No Shell Injection:** Subprocess calls pass argument lists with `shell=False`.
- **Pipe Through Proxy:** Pipe read-only CLI commands through `bin/rtk`.

## Workflow

1. Orient on cluster context, `temporal` pods, `PodMonitoring` CRDs, and `temporal operator cluster health`:
   ```bash
   python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py status | bin/rtk
   ```
2. Verify Prometheus metrics endpoints (`:9090/metrics` server, `:9091/metrics` worker, and `PodMonitoring`):
   ```bash
   python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py metrics | bin/rtk
   ```
3. Run a non-destructive smoke workflow (`health` -> `start` -> `describe` -> `list` -> `terminate` cleanup):
   ```bash
   python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py smoke --workflow-id smoke-check | bin/rtk
   ```
4. Inspect or operate workflows (`list|describe|query|update|cancel|history`) or forward Web UI (`:8233`):
   ```bash
   python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow list --limit 20 | bin/rtk
   python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py ui --local-port 8233
   ```
5. Print ephemeral GCP fleet spin-up or teardown toggle commands (propose-only; stop for explicit user confirmation before applying or destroying):
   ```bash
   python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py up --cloudsql off --fleet on | bin/rtk
   python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py down --include-infra | bin/rtk
   ```
6. Post-check: confirm smoke workflow terminated cleanly (`workflow list`), `status` reports `SERVING`, and no leftover port-forward process remains.

## Reference & Script Routing Index

| Artifact | Purpose | Load when |
| :--- | :--- | :--- |
| `scripts/temporal_fleet.py` | Stdlib Python 3 CLI (`status`, `inventory`, `ui`, `smoke`, `metrics`, `workflow`, `up`, `down`) | Running any fleet probe, smoke test, workflow wrapper, or up/down command printer |
| `references/fleet-commands.md` | Signal -> Probe -> Decision cheat sheet, Temporal `0.72.0` gotchas, volatile facts | Troubleshooting unhealthy pods, metric prefix mismatches, Cloud SQL PSA egress, or BinAuthz rejections |

## Error Recovery

| Failure / Symptom | Cause | Concrete Fix |
| :--- | :--- | :--- |
| `No running admintools pod found` | Temporal `admintools` Deployment absent, wrong `--namespace`, or wrong `KUBECONFIG` | Verify context via `kubectl config current-context`, pass `--kubeconfig` or `--mode local`, and inspect `kubectl get pods -n temporal` |
| `temporal operator cluster health` fails | Schema migration job still running or Cloud SQL PSA egress (`TCP 5432`) blocked | Check `kubectl get jobs -n temporal` and `kubectl logs -n temporal -l app.kubernetes.io/component=frontend --tail=80`; verify PSA egress firewall rule |
| `service_requests=True, temporal_service_requests=False` | Temporal `0.72.0` emits unprefixed `service_requests` metrics by default | Confirm dashboard queries `prometheus.googleapis.com/service_requests/counter` or propose setting `server.metrics.prefix: temporal_` |
| `worker :9091/metrics` reports `[skip]` | Ephemeral worker fleet (`apps.temporal-fleet.enabled`) is `false` or Spot pod evicted | Leave skipped when fleet is intentionally off; otherwise check `kubectl get deploy,events -n temporal` and pass `--require-worker` |
| `port-forward` exits immediately during `metrics` or `ui` | Target pod/service missing, local port busy, or RBAC denies `pods/portforward` | Pass an alternate `--local-port` for `ui`, verify target pod is `Running`, and confirm cluster RBAC allows port-forwarding |
| `smoke` leaves workflow running after error | Network interruption or early failure before cleanup completed | Run `python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow list --query 'WorkflowId="<id>"'` and cancel or terminate the leftover execution |
