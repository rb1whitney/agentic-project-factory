# Your Cloud Cluster Works. That's the Problem.

**People say spinning up a cloud Kubernetes cluster is easy—and it is. Everything after `kubectl get pods` is what blindsides you.**

**Why read this:** Moving off a laptop (`k3s`) into Google Cloud—even on Free Trial credits—breaks every habit that worked locally. Instead of softballing the setup, this walkthrough takes you through the real journey so you avoid blown credits, ancient static Service Account keys, flooded logs, and debugging cloud defaults with only a coding agent.

**What I found:**
- Static Service Account JSON keys are ancient news: keyless impersonation and Workload Identity (`svc.id.goog`) remove long-lived keys from Terraform and pods.
- A `250` GB regional SSD quota in `us-central1` capped GKE Autopilot at two nodes, stalling high-availability pods until in-cluster bloat was stripped.
- Unfiltered `/healthz` probes flood Cloud Logging ingestion, turning a harmless laptop habit into noisy cloud spend.

**Why I did this:** I wanted to spin up a real multi-service app as fast as possible on free credits to test a Semantic Graph for AWS, GCP, and Kubernetes—and see what actually breaks on the way from local to cloud.

**What to do about it:** Ditch static keys, pair **Cloud Assist** (or AWS's assistant) with your coding agent, use **ArgoCD** and **Crossplane** for multi-cloud parity, and run hostile review rounds before shipping.

---

## Background: Local Clusters Hide What Cloud Demands

Starting locally is always the right move when you are learning Kubernetes or iterating on application code. On a laptop running `k3s`—a lightweight single-binary Kubernetes distribution—one command gives you a control plane, worker node, and local networking. Compute costs nothing, disk space comes off your own drive, logs never generate an invoice, and your pods do not need cloud IAM credentials just to read a secret.

Moving that exact workload into the cloud shatters that illusion fast. Kubernetes in the cloud is never just Kubernetes. It sits inside a surrounding cloud operating system of Identity and Access Management (IAM), Virtual Private Cloud (VPC) networking, Cloud Network Address Translation (NAT), Cloud Key Management Service (KMS) encryption, regional compute quotas, and metered billing.

To test how fast I could take a real workload from zero to live across clouds—originally spun up so I could test a new Semantic Graph across AWS, GCP, and Kubernetes—I used a three-service reference platform (`managed-cloud-infra`). The app splits into three microservices written in three languages: `edge-gateway` in Go, `cloud-boot-app` in Java Spring Boot, and `audit-service` in Python. They talk over Istio—a service mesh that encrypts pod-to-pod traffic using mutual TLS (mTLS), meaning both caller and receiver verify cryptographic certificates—while External Secrets Operator (ESO) syncs credentials from a secret store into Kubernetes `Secret` objects.

Locally on `k3s`, the platform booted cleanly with OpenBao (an open-source secrets vault) and Crossplane (a Kubernetes-native infrastructure controller). Because I am stingy with cloud spend, I chose to run the GCP side on Free Trial credits rather than paying out of pocket—and refused to softball the setup just to make a demo look pretty. What happened next is what every newcomer actually runs into when they try to do this properly on their own.

---

## How I Tested It

I ran the full local-to-cloud lifecycle from scratch on a fresh GCP Free Trial billing account (`us-central1` region) using Terraform, `gcloud`, `helm`, `kubectl`, `podman`, and Python verification scripts:

- **Local baseline:** Single-node `k3s` running the `local` Kustomize overlay with self-hosted Istio, OpenBao, and Crossplane.
- **GCP dev lifecycle:** A single-replica `dev` cluster (`three-service-mesh-dev-gke`) provisioned through two-tier Terraform (`workspaces/gcp-bootstrap` followed by `workspaces/gcp`) using keyless Service Account impersonation.
- **GCP staging HA lifecycle:** Full teardown of `dev`, followed by a fresh high-availability (HA) `staging` cluster (`three-service-mesh-staging-gke`) with `PodDisruptionBudget` policies (`minAvailable: 1` per service) using the `gcp-staging` overlay.
- **Adversarial review loop:** Before trusting any cloud setup, I ran two rounds of outright hostile reviewer agents—splitting focus across **security**, **reliability (SRE)**, **Kubernetes**, and **individual clouds (GCP and AWS)**—cross-checked with cloud-native guidance from **Cloud Assist**.
- **Automated scoring & teardown:** Every cluster had to pass a Python GKE/Mesh health probe (`check_gke_cluster_health.py`) plus `verify_deployment.py gcp` running `19` post-deployment checks (including `3` live end-to-end HTTP and HMAC-signed `POST` checks through the public LoadBalancer), followed by a full teardown of both `staging` and `gcp-bootstrap`.

---

## Problem 1: Getting Access, Free Credits, Quotas, and Clean Teardown

When you move from a laptop to the cloud, your first battle is not YAML—it is getting access, staying inside free credits, and making sure you can turn everything off cleanly when you are done. If you are stingy like me, you start with Free Trial credits and quickly discover three traps quickstarts never mention.

First, billing APIs reject fresh local credentials. Our bootstrap Terraform tried to wire a budget alert (`google_billing_budget`, configured with `monthly_budget_usd` set to `50`) right after enabling `billingbudgets.googleapis.com`. Even with the API enabled on our new project, Terraform failed with `403 SERVICE_DISABLED` against an unrelated internal CLI project. Local Application Default Credentials (ADC) do not automatically attach your new project as the billing and quota project for project-less Billing APIs until you explicitly export `USER_PROJECT_OVERRIDE=true` and `GOOGLE_BILLING_PROJECT`.

Second, Free Trial regional quotas cap high availability before you expect it. When we promoted from `dev` to `staging` with HA replicas alongside ArgoCD, OpenBao, Crossplane, Gatekeeper, Kiali, and Grafana Agent, pods stalled in `Pending` with `FailedScaleUp: GCE quota exceeded`. Checking regional quotas exposed the ceiling: GCP Free Trial projects cap `SSD_TOTAL_GB` in `us-central1`, and each GKE Autopilot node claims roughly `100` GB for its boot SSD while OpenBao (`ha.enabled: true` in `values.yaml`) requests `10Gi` persistent volumes. Once two nodes were up, a third node physically could not schedule under the SSD cap.

Third, idle infrastructure keeps ticking and teardown fights back. Even with zero user traffic, a single Cloud NAT gateway and an L4 LoadBalancer `ForwardingRule` sit outside your pods draining trial credits. Worse, deleting a cloud cluster is nothing like wiping `k3s`: deleting OpenBao PersistentVolumeClaims with `--wait=true` deadlocked because the `openbao-0` StatefulSet pod still held the `pvc-protection` finalizer. Once we fixed StatefulSet ordering, `terraform destroy` still failed on the very last resource—the VPC—because Google's Traffic Director created `gke-csm-*` firewall rules outside Terraform state. Even destroying `gcp-bootstrap` failed until every historical `.tfstate` and `.tflock` version was purged from the versioned GCS state bucket.

What this means: getting started on free credits is easy; designing within regional quotas and testing your teardown path before you trust your apply path is what keeps free credits from turning into surprise bills or stuck VPCs.

---

## Problem 2: Connecting Securely—Why Service Accounts Are Ancient News

On `k3s`, connecting an app to a database or secret store is trivial because everything lives on one machine. In the cloud, the hardest question for any newcomer is deceptively simple: **how do you connect to something securely?**

Most beginners reach for what old tutorials taught them: generate a long-lived Service Account JSON key file on GCP (or an `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` pair on AWS), paste it into a `.env` file or Kubernetes `Secret`, and move on. **Static Service Account keys are ancient news—and a massive security liability.** One leaked repo commit or laptop backup gives an attacker permanent access to your cloud project.

On GCP, securing connections properly means replacing static keys at two distinct layers:

- **Human and Terraform access (Keyless Impersonation):** Instead of downloading a Service Account JSON key to run Terraform, our `gcp-bootstrap` workspace grants your authenticated developer identity `roles/iam.serviceAccountTokenCreator` on a dedicated `deployer` Service Account. Terraform authenticates using short-lived impersonated tokens via `gcloud`, leaving zero long-lived keys on disk.
- **Pod-to-Cloud access (Workload Identity):** Inside Kubernetes, pods should never hold static cloud keys either. GKE Workload Identity binds a Kubernetes ServiceAccount (`external-secrets`) directly to a GCP Service Account via IAM (`roles/iam.workloadIdentityUser`), allowing External Secrets Operator to fetch secrets from GCP Secret Manager using short-lived federated tokens.
- **Managed Mesh & Autopilot Guardrails:** Moving from local `k3s` to GKE Autopilot also changes how pod-to-pod identity works. Locally, self-hosted Istio (`istio-base`, `istio-cni`, `istiod`) worked out of the box using `cluster.local` certificates. On GKE Autopilot, `GKE Warden` rejected `istio-cni` from touching `kube-system`, blocked `NET_ADMIN`/`SYS_ADMIN` capabilities and writable `hostPath` mounts, and left pods stuck in `Init:CrashLoopBackOff`. Switching to Google-managed Cloud Service Mesh (`asm-managed`) fixed the CNI block, yet external requests still returned `HTTP 503` until we rewrote every `AuthorizationPolicy` principal from `cluster.local` to `<PROJECT_ID>.svc.id.goog`—the Workload Identity trust domain—and deleted stale self-hosted Istio webhooks (`istio-validator-istio-system` and `istiod-default-validator`).

Add in GCP Service Account IDs capping at `30` characters (our first `${project_name}-external-secrets-wi` name hit `38` characters and failed `terraform plan`) and `60`-minute Artifact Registry token expirations (`gcloud auth print-access-token | podman login`), and you quickly see why local-to-cloud security trips newcomers up. You also see why **abstracting cloud internals** matters: no application team should have to learn `svc.id.goog` on GCP, IAM Roles for Service Accounts on AWS, and KMS specifics just to deploy a Spring Boot service. At the same time, pitching tools like Crossplane as a free lunch hides a real tax—Crossplane controllers eat scarce CPU, memory, and SSD slots on small clusters (one reason we kept Crossplane on `k3s` but disabled it in `values-gcp-staging.yaml`) and still do not erase the day-zero IAM and bootstrap work underneath.

---

## Problem 3: Local Habits Flood the Cloud—and Solo Agents Miss the Blind Spots

The third gap catches people who already got their cluster running: bringing harmless local habits into the cloud creates silent operational floods, and trying to debug them with only a local coding agent leaves you blind.

On a laptop, every microservice exposes `/healthz` and `/readyz` probes so Kubernetes can check container health. Locally, those probe logs scroll harmlessly past in terminal stdout. In GCP, GKE ships container and system logs straight into Cloud Logging. Without filtering, constant `/healthz`, `/readyz`, and `kube-probe` traffic floods your Cloud Logging ingestion pipeline with repetitive noise—burning through trial ingestion quotas and burying the real `5xx` or OOM errors you actually need to see. Meanwhile, copying heavy in-cluster observability stacks (Prometheus, Grafana, Kiali) onto a Free Trial cluster eats scarce SSD and memory slots that your application needs to run.

Even worse is how most engineers try to solve these cloud problems today: they open a single local coding agent (Claude Code, Codex, or Antigravity) and ask it to write Terraform, fix IAM errors, and debug GKE. **Doing cloud infrastructure with only your local coding agent is the wrong way—and puts a newcomer at a serious disadvantage.**

Your coding agent is great at editing files in your repo, but it does not live inside your cloud control plane. It guesses at regional quotas, misses live IAM quirks, forgets idle NAT cost drivers, and happily grades its own homework if you let it. Two habits fix that immediately:

- **Treat Cloud Assist (and AWS's Assistant) as Your Cloud Advisor:** On GCP, **Cloud Assist** sits directly inside the cloud console with live awareness of your project, IAM posture, VPC, and cost drivers—just like **Amazon Q Developer** (or AWS's MCP server) does on AWS. Think of Cloud Assist as a senior cloud advisor sitting next to you and your coding agent: ask it about quotas, secure keyless patterns, and live errors *before* letting your repo agent rewrite Terraform.
- **Create Hostile Reviewer Agents Across 2–3 Turns:** Never trust a single pass from a helpful agent. Spin up **outright hostile** reviewer agents across `2` to `3` focused turns—one dedicated strictly to **security**, one to **reliability and SRE**, and one per **individual cloud (GCP or AWS)**—and cross-check their findings against Cloud Assist or AWS's assistant (via MCP if you like). Hostile agents catch what polite agents gloss over: hardcoded project IDs, `enable_private_endpoint = false`, missing `depends_on` ordering, polyglot `.dockerignore` bombs (`podman build` OOMing by copying `.terraform/` provider binaries), and broken destroy sequences.

---

## Fixes: What Changed, Before/After, and Trade-Offs

Every failure above became a concrete code or workflow fix, verified across our `dev` and `staging` GCP runs:

- **Keyless Access & Deterministic Bootstrap:** Replaced static keys with keyless Service Account impersonation in `workspaces/gcp-bootstrap`, Workload Identity (`svc.id.goog`) for ESO + GCP Secret Manager, KMS etcd encryption, shortened SA IDs (`-eso-wi`, `-openbao-wi`), explicit `depends_on` edges on API enablement and `autopilot_cluster`, and `USER_PROJECT_OVERRIDE=true` + `GOOGLE_BILLING_PROJECT` in `bootstrap_gcp_project.sh`. Trade-off: `google_monitoring_alert_policy` hit a transient `404` once immediately after creating a fresh log-based metric due to GCP eventual consistency, requiring a second `plan`/`apply`.
- **Log Filtering & Cloud-Native Telemetry:** Added a Cloud Logging exclusion filter in `modules/gcp/telemetry.tf` to drop `/healthz`, `/readyz`, and `kube-probe` logs before ingestion, created three log-based metrics (`istio_5xx_errors`, `eso_sync_failures`, `k8s_oom_events`), wired an alert policy, and added a four-widget Cloud Monitoring dashboard. Trade-off: dropping probe logs saves ingestion quota and noise, but means you inspect Kubernetes pod events rather than Cloud Logging if a readiness probe itself is misconfigured.
- **Quota-Sized HA & Managed Mesh:** In `values-gcp-staging.yaml`, disabled redundant in-cluster addons (`openbao`, `cnpg-operator`, `gatekeeper`, `kiali`, `grafana-agent`, `crossplane`) in favor of GCP Secret Manager, Cloud Logging/Monitoring, and Autopilot Warden. In `bootstrap_gcp_mesh.sh`, passed Helm `--set` flags (`dex.enabled=false`, `notifications.enabled=false`, `applicationSet.enabled=false`) to trim unused ArgoCD sub-controllers. Enabled `mesh.googleapis.com` and Fleet `servicemesh` (`MANAGEMENT_AUTOMATIC`) in `modules/gcp/fleet.tf`, fixed a Helm Sprig `default true false` bug in `cluster-apps.yaml`, and rewrote `AuthorizationPolicy` trust domains in the `gcp` and `gcp-staging` overlays. Before: HA pods stalled `Pending` on two nodes. After: all six HA pods (`2` replicas across `3` microservices) reached `2/2 Running` with `PodDisruptionBudget` (`ALLOWED DISRUPTIONS: 1`), passing `7/7` cluster health checks and the full `verify_deployment.py gcp` suite. Trade-off: you give up in-cluster Kiali/OpenBao UIs and custom `EnvoyFilter` parity on `asm-managed` in exchange for fitting HA inside Free Trial limits.
- **Advisor + Hostile Agent Loop + Codified Teardown:** Codified repeatable lifecycle scripts in `projects/managed-cloud-infra/.agent/skills/skill-gcp-troubleshooting/scripts/` (`bootstrap_gcp_project.sh`, `deploy_gcp_infra.sh`, `bootstrap_gcp_mesh.sh`, `check_gke_cluster_health.py`, `teardown_gcp_all.sh`), paired with **Cloud Assist** as live advisor and multi-round hostile domain reviewers. Updated `pre_destroy_gcp.sh` to delete `openbao` StatefulSets before PVCs, and `teardown_gcp_all.sh` to delete remaining VPC firewall rules (including orphaned `gke-csm-*` rules) on retry and optionally purge versioned GCS buckets (`--full`). Trade-off: scripts require exporting target environment variables (`GCP_PROJECT_ID`, `DEPLOYER_SA`, `STATE_BUCKET`, `KUBECONFIG`) up front so every step stays isolated from local `k3s` configs.
- **ArgoCD + Crossplane for Multi-Cloud Parity:** Pairing **ArgoCD** (GitOps sync across `local`, `gcp`, `gcp-staging`, `aws`, and `aws-staging` overlays) with **Crossplane** (abstracting buckets, databases, and Helm releases behind one `XCloudBootApp` / `XThreeServiceMesh` API so claims switch clouds with a single `provider: gcp` or `provider: aws` label) gives you true multi-cloud portability. Just budget for Crossplane's controller footprint on small clusters and keep day-zero IAM/billing bootstrap in Terraform.

---

## Supporting Evidence

- **Google Cloud Documentation (official vendor docs, verified 2026-11-27, high confidence for platform behavior):** Confirms GKE Autopilot Warden restrictions on `kube-system`, `NET_ADMIN`/`SYS_ADMIN`, and writable `hostPath` mounts (`https://docs.cloud.google.com/kubernetes-engine/docs/concepts/autopilot-security`), plus Workload Identity `svc.id.goog` SPIFFE trust domains (`https://docs.cloud.google.com/kubernetes-engine/docs/how-to/workload-identity`).
- **Cloud Assist & AWS Assistant Advisor Pattern (cloud vendor tooling, observed in-session):** Cloud Assist provides GCP-native IAM, quota, cost, and architecture guidance against live project state—mirroring **Amazon Q Developer** (and AWS MCP tooling) on AWS. Pairing a cloud advisor with hostile domain-specific review agents surfaces live cloud edge cases that solo coding agents miss.
- **Live AWS EKS Dev Run (in-repo sibling deployment, `us-east-2`):** To validate multi-cloud abstraction beyond GCP, `workspaces/aws` (`dev`) ran live in `us-east-2` (`90` resources created and destroyed cleanly, passing `verify_deployment.py aws`). Skipping EKS Auto Mode (due to per-instance fee/Free-plan limits) and running managed node groups with self-hosted Istio surfaced AWS equivalents of the same core gaps: IAM/OIDC setup, CloudWatch log retention, NLB/ENI destroy ordering, and local `EnvoyFilter` rate-limit tuning (`191` `HTTP 429` responses out of a `250`-request burst).

---

## Traps to Watch Out For

- **Hardcoded project IDs in GitOps overlays:** Rendered files in `managed-cloud-infra` (`overlays/gcp/kustomization.yaml`, `overlays/gcp-staging/kustomization.yaml`, `cluster-secret-store.yaml`, and `three-service-mesh-applicationset.yaml`) still contain the test project ID (`three-service-mesh-dev-af8697`) and gateway IP (`35.193.217.34`), and `bootstrap_gcp_mesh.sh` does not automatically run `bin/render_cloud_overlays.sh`. Fix: run `render_cloud_overlays.sh` or substitute your own project ID and IP placeholders before syncing ArgoCD.
- **Artifact Registry token expiry:** Running Terraform first and building container images later in the same session causes `podman push` to fail once the `gcloud auth print-access-token` credential expires. Fix: re-run `podman login` immediately before `podman push`, as automated in `deploy_gcp_infra.sh`.
- **Silent `terraform plan` hangs in automation:** Calling `terraform plan` without `-input=false` and explicit `-var` flags for required variables (`billing_account_id`, `developer_user_email`) blocks indefinitely waiting on `stdin` with zero output. Fix: always pass `-input=false` and explicit `-var` flags.
- **Polyglot `.dockerignore` omissions and kubeconfig collisions:** Running `podman build` in a repo containing `.terraform/` provider binaries (such as sibling `projects/cloud-boot-app`) can exhaust memory if `.dockerignore` omits `**/.terraform` and `*.tfstate*`, while sharing root-owned `/etc/rancher/k3s/k3s.yaml` risks permission failures. Fix: exclude `**/.terraform` in `.dockerignore` and isolate cloud `KUBECONFIG` paths (such as `~/.kube/gke-staging.yaml`).

---

## When to Use It, and How

Use this progression whenever you want to build real cloud Kubernetes habits without burning Free Trial credits or getting stuck in manual CLI guesswork:

- **Start locally (`k3s`) for app and policy iteration:** Use the `local` overlay with self-hosted Istio, OpenBao, and Crossplane when iterating fast on microservice code, mTLS routing, or `AuthorizationPolicy` rules offline—where compute, disk, and logs cost nothing.
- **Move to GCP Free Trial (`dev` -> `gcp-staging`) to master cloud fundamentals:** Use `gcp-bootstrap` + `workspaces/gcp` with Cloud Service Mesh (`asm-managed`), Cloud Logging probe exclusions, and GCP Secret Manager to practice keyless impersonation, Workload Identity, quota sizing, and clean `teardown_gcp_all.sh` runs.
- **Pair Cloud Assist (or AWS's Assistant) with hostile review agents:** Ask **Cloud Assist** (or **Amazon Q Developer** / AWS MCP) about regional quotas, IAM defaults, and idle cost drivers first, then run separate hostile agent passes for **security**, **reliability**, and **cloud provider** before merging.
- **Harden before production traffic:** Current `modules/gcp/main.tf` hardcodes `enable_private_endpoint = false` for Free Trial convenience and uses local ADC impersonation. Production setups must expose `enable_private_endpoint` behind an Identity-Aware Proxy (IAP) bastion and switch Terraform auth to OIDC Workload Identity Federation.

Ownership by layer in this workspace:

- **Terraform modules (`modules/gcp/`, `workspaces/`):** Platform engineering owns VPC, Cloud NAT, KMS, Artifact Registry, GKE Autopilot, Fleet Cloud Service Mesh, budget alerts, and Cloud Logging/Monitoring telemetry.
- **GitOps & Kustomize (`gitops-platform/`):** Platform owners maintain `base/three-service-mesh/` and the five environment overlays (`local`, `gcp`, `gcp-staging`, `aws`, `aws-staging`) so app teams never write cloud-specific IAM or mesh plumbing, while `.agent/skills/skill-gcp-troubleshooting/scripts/` holds codified lifecycle scripts. (Note: `Sidecar`/`EnvoyFilter` hardening and moving the GCP `ServiceEntry` out of `base/` remain staged on a local feature branch rather than `origin/main`.)
- **Cloud Advisor + Hostile Review (Operator + Cloud Assist + Agents):** The engineer owns consulting Cloud Assist (or AWS's assistant via console or MCP) and running hostile security/SRE/cloud review turns before approving `apply`.
- **CI & Verification (`bin/verify_deployment.py`, `.github/workflows/apps-ci.yml`):** Automated CI runs `go vet`/`go test`, Python `unittest`, and `kubectl kustomize` across `base` plus `local`, `aws`, and `gcp` overlays; staging overlays, Helm checks, and live cluster verification run on demand.

---

## Open Questions

- **AWS multi-cloud expansion and abstraction parity:** With AWS actively entering the mix alongside GCP (`workspaces/aws` `dev` validated in `us-east-2` and Claude expanding AWS automation), `aws-staging` has only been validated offline with `kubectl kustomize`, and the GCP `ServiceEntry` (`secretmanager.googleapis.com`) inside `base/three-service-mesh/` still needs to move strictly into `gcp*` overlays so application teams stay insulated from cloud specifics.
- **Hardened private endpoint + OIDC CI in live runs:** Putting the GKE control plane behind `enable_private_endpoint = true` with an IAP bastion and running Terraform via OIDC Workload Identity Federation in CI are documented targets, not yet executed live.
- **Sustained load and node-drain chaos on GKE:** Rate-limit load bursts (`429` verification) ran on AWS `dev`, but neither `429` bursts nor live node-drain chaos drills ran against GKE Autopilot `staging`.

---

## Call to Action

Next time you spin up a cloud cluster, refuse to stop at `kubectl get nodes`—and do not go cloud-alone with a single friendly coding agent. Ditch static Service Account keys for Workload Identity, filter noisy health probes before they flood Cloud Logging, lean on **Cloud Assist** (or AWS's assistant), use **ArgoCD** and **Crossplane** when deploying across multiple clouds, and pit hostile security, reliability, and cloud agents against your config before you run `apply`.

---

## Ending

Building a cluster takes one command; building one you can secure, afford, and tear down cleanly means learning every cloud layer your laptop hid. Every quota wall, log flood, and IAM rejection is part of that education—no shortcuts needed. Your cluster works, and pairing a cloud advisor with hostile verification is how you make sure it actually holds up.

---

## Limits and How to Reproduce

- **Sample sizes & scope:** Tested on one fresh GCP Free Trial project (`three-service-mesh-dev-af8697`, `us-central1`), one `dev` lifecycle, and one HA `staging` lifecycle across two Autopilot nodes, alongside one live AWS `dev` run (`us-east-2`) for cross-cloud comparison and two rounds of multi-specialist hostile agent reviews.
- **Offline validation:** Verified in-repo tests for `test_verify_deployment.py` (`10/10` local; `9/9` on `origin/main`), `go test -race` (`edge-gateway`), Python `unittest` (`audit-service`), `test_aws_gitops.py`, `kubectl kustomize` across `6` targets (`base` plus all five overlays), and `helm template` (`values.yaml`, `values-gcp-staging.yaml`).
- **Caveats:** Cloud Assist guidance and Free Trial quota behavior reflect a single `us-central1` Free Trial session rather than multi-month production billing invoices; `.dockerignore` fixes for `cloud-boot-app` live in the sibling `projects/cloud-boot-app` repo rather than inside `managed-cloud-infra`.
- **Reproduce:** Clone `https://github.com/rb1whitney/managed-cloud-infra`, authenticate `gcloud auth login` and `gcloud auth application-default login`, update project-ID placeholders in the `gcp*` overlays (or run `bin/render_cloud_overlays.sh`), and run the lifecycle scripts in `.agent/skills/skill-gcp-troubleshooting/scripts/` (see Appendix).

---

## Appendix: Reusable Lifecycle Commands

Codified full-lifecycle commands from `managed-cloud-infra` (exporting required variables between bootstrap and deploy so every script isolates its project, state bucket, and `KUBECONFIG`):

```bash
# 1. Bootstrap project, budget alert (with ADC quota override), state bucket & deployer SA
./.agent/skills/skill-gcp-troubleshooting/scripts/bootstrap_gcp_project.sh \
  <BILLING_ACCOUNT_ID> <DEVELOPER_USER_EMAIL>

# Export outputs from step 1 before running steps 2-5
export GCP_PROJECT_ID="<YOUR_GCP_PROJECT_ID>"
export STATE_BUCKET="<YOUR_STATE_BUCKET>"
export DEPLOYER_SA="<YOUR_DEPLOYER_SA_EMAIL>"
export KUBECONFIG="$HOME/.kube/gke-staging.yaml"

# 2. Provision VPC, GKE Autopilot, Cloud Service Mesh, KMS, AR & push :v0.1.0 images
./.agent/skills/skill-gcp-troubleshooting/scripts/deploy_gcp_infra.sh staging

# 3. Seed Secret Manager, install ArgoCD, wait for asm-managed, bind ESO WI & apply HA overlay
./.agent/skills/skill-gcp-troubleshooting/scripts/bootstrap_gcp_mesh.sh staging

# 4. Run GKE/Mesh health probe + deployment verification suite
python3 .agent/skills/skill-gcp-troubleshooting/scripts/check_gke_cluster_health.py \
  --project "$GCP_PROJECT_ID" --kubeconfig "$KUBECONFIG"
python3 bin/verify_deployment.py gcp

# 5. Clean teardown (deletes LB/STS/PVCs, VPC firewalls on retry, and --full project if desired)
./.agent/skills/skill-gcp-troubleshooting/scripts/teardown_gcp_all.sh staging
```
