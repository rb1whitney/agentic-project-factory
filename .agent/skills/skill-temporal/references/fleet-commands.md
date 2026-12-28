# Temporal Fleet Operations: Read the Signals

**Read when**: diagnosing, smoke-testing, scraping metrics, inspecting workflows, or preparing ephemeral up/down commands for the Temporal fleet on GKE Autopilot. Orient with `temporal_fleet.py status` and `metrics`; all infrastructure mutations are propose-only.

## Probe Status

`temporal_fleet.py` commands were validated with `--help` and `--dry-run` against the live Temporal `0.72.0` GKE Autopilot contract (`admintools` pod, `:9090` server metrics, `:9091` worker metrics, `svc/temporal-web:8080` Web UI forwarded to local `:8233`).

## Signal -> Probe -> Decision

| Signal | Secondary probe | Decision (propose, then wait) |
| :--- | :--- | :--- |
| `status` fails on `kubectl config current-context` | `KUBECONFIG=~/.kube/gke-dev.yaml kubectl cluster-info` | Re-export kubeconfig or fetch GKE credentials before retrying Temporal commands |
| `temporal operator cluster health` not `SERVING` | `kubectl logs -n temporal -l app.kubernetes.io/component=frontend --tail=80` | Wait for `temporal-schema-*` job completion; if SQL connection times out, inspect Cloud SQL PSA egress rule (`TCP 5432`) |
| `server :9090/metrics` reports `service_requests=True, temporal_service_requests=False` | `kubectl get podmonitoring -n temporal -o yaml` | Temporal `0.72.0` omits `temporal_` prefix by default; align Cloud Monitoring dashboard filter to `prometheus.googleapis.com/service_requests/counter` or propose `server.metrics.prefix: temporal_` |
| `worker :9091/metrics` returns `[skip]` | `kubectl get deploy,pods -n temporal -l app.kubernetes.io/part-of=factory-orchestrator` | Ephemeral worker fleet toggle `apps.temporal-fleet.enabled` is `false` or Spot pod not scheduled; pass `--require-worker` only when fleet should be up |
| Image pull stalls or fails in Autopilot | `kubectl describe pod -n temporal <pod>` | Check `allow_https_egress` (`TCP 443` via Cloud NAT) and Binary Authorization policy (`docker.io/temporalio/*`, not bare `temporalio/*`) |
| In-cluster Postgres PVC stuck `Pending` | `kubectl describe pvc -n temporal` | Verify `standard-rwo` storageClass and GCP Free Trial `250GB` `SSD_TOTAL_GB` quota; or switch to `enable_temporal_cloudsql=true` |
| Spot worker pod evicted or preempted | `kubectl get events -n temporal --sort-by=.lastTimestamp` | Expected on `cloud.google.com/gke-spot: "true"`; confirm Deployment recreates pod and Temporal retries activity tasks |
| Need Web UI locally | `python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py ui` | Opens `http://127.0.0.1:8233` via `kubectl port-forward svc/temporal-web 8233:8080`; stop with `Ctrl-C` when done |
| Smoke workflow left `Running` | `python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow list --query 'WorkflowId="<id>"'` | Cancel or terminate the leftover smoke workflow ID; verify `smoke` exited `0` |
| Ready to spin up or tear down fleet | `python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py up` or `down --include-infra` | Review printed plan commands only; obtain explicit user confirmation before any apply or destructive teardown |

## Quick Command Cheat Sheet

```bash
# Status (context, pods, PodMonitoring, cluster health)
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py status | bin/rtk

# Single-pane inventory (pods/Spot, PVCs vs 250 GiB quota, PodMonitoring, optional GCP/CAI)
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py inventory | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py inventory --project <gcp-project-id> --cai | bin/rtk

# Metrics scrape (:9090 server + :9091 worker + PodMonitoring)
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py metrics | bin/rtk

# Smoke workflow lifecycle (health -> start -> describe -> list -> terminate)
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py smoke --workflow-id smoke-check | bin/rtk

# Workflow inspection wrappers
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow list --limit 20 | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow describe -w <workflow_id> | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow history -w <workflow_id> | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow query -w <workflow_id> --name <handler> | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow update -w <workflow_id> --name <handler> --input '{}' | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py workflow cancel -w <workflow_id> --reason "operator stop" | bin/rtk

# Web UI port-forward (local :8233 -> svc/temporal-web :8080)
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py ui --local-port 8233

# Ephemeral lifecycle command printers (never auto-execute)
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py up --cloudsql on --fleet on | bin/rtk
python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py down --include-infra | bin/rtk
```

## Gotchas

- **Default metric prefix:** Temporal server `0.72.0` emits `service_requests` without a `temporal_` prefix unless `server.metrics.prefix` is explicitly configured.
- **Autopilot hardened containers:** Worker containers run with `readOnlyRootFilesystem: true` and non-root security context; `temporal_fleet.py metrics` uses an ephemeral `kubectl port-forward` + stdlib HTTP GET instead of `exec curl/wget`.
- **Cloud SQL PSA & NAT egress:** `modules/gcp/vpc.tf` has a priority `65534` deny-all egress rule; Cloud SQL requires `TCP 5432` egress to the PSA `/24` range and image pulls require `TCP 443` egress via Cloud NAT.
- **Binary Authorization patterns:** GKE rejects bare `temporalio/*`; use full registry domain `docker.io/temporalio/*` or the regional Artifact Registry repository path.
- **Stale `admintools` restarts on boot:** `frontend`/`history`/`matching`/`worker` may log 1-2 restarts while `temporal-schema-1` finishes migrations; wait for the schema Job to report `Complete 1/1` before diagnosing crashloops.
- **No silent spend or teardown:** `up` and `down` print commands only. Never run Terraform apply or destroy without explicit user confirmation of the saved plan file.

## Volatile facts (re-verify)

| Claim | As of | Source | Search query |
| :--- | :--- | :--- | :--- |
| Temporal Helm chart `0.72.0` deploys Web UI Service on port `8080`, gRPC frontend on `7233`, and Prometheus metrics on `9090` | 2026-12-19 | https://docs.temporal.io/self-hosted-guide/deployment | `temporal helm chart default ports 7233 8080 9090` |
| GKE Managed Service for Prometheus scrapes workloads via `monitoring.googleapis.com/v1` `PodMonitoring` CRDs | 2026-12-19 | https://cloud.google.com/kubernetes-engine/docs/how-to/managed-prometheus | `GKE PodMonitoring CRD monitoring.googleapis.com/v1` |
| GKE Autopilot Spot pods are selected via nodeSelector `cloud.google.com/gke-spot: "true"` | 2026-12-19 | https://cloud.google.com/kubernetes-engine/docs/how-to/autopilot-spot-pods | `GKE Autopilot Spot pods nodeSelector cloud.google.com/gke-spot` |
