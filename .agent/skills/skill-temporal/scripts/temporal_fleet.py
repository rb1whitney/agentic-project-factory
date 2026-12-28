#!/usr/bin/env python3
"""CLI helper for operating the ephemeral Temporal fleet on GKE Autopilot.

Stdlib-only wrapper around kubectl and the temporal CLI (via admintools pod or
local binary). Never executes terraform apply/destroy or approval-skipping flags;
`up` and `down` only print operator commands for explicit user review.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Sequence

DEFAULT_NAMESPACE = "temporal"
DEFAULT_ADDRESS = "temporal-frontend.temporal.svc.cluster.local:7233"
DEFAULT_UI_SERVICE = "temporal-web"
DEFAULT_UI_PORT = 8233
DEFAULT_UI_REMOTE_PORT = 8080
DEFAULT_SERVER_SELECTOR = "app.kubernetes.io/name=temporal,app.kubernetes.io/component=frontend"
DEFAULT_SERVER_FALLBACK_SELECTOR = "app.kubernetes.io/name=temporal"
DEFAULT_ADMINTOOLS_SELECTOR = "app.kubernetes.io/component=admintools"
DEFAULT_WORKER_SELECTOR = "app.kubernetes.io/part-of=factory-orchestrator"
DEFAULT_SSD_QUOTA_GIB = 250.0
CAI_BILLABLE_TYPES = (
    "sqladmin.googleapis.com/Instance,"
    "container.googleapis.com/Cluster,"
    "storage.googleapis.com/Bucket,"
    "compute.googleapis.com/Router,"
    "compute.googleapis.com/Address,"
    "artifactregistry.googleapis.com/Repository"
)


def _kubectl_base(args: argparse.Namespace) -> list[str]:
    cmd = ["kubectl"]
    if args.kubeconfig:
        cmd.extend(["--kubeconfig", args.kubeconfig])
    if args.context:
        cmd.extend(["--context", args.context])
    return cmd


def _format_cmd(cmd: Sequence[str]) -> str:
    return " ".join(shlex.quote(part) for part in cmd)


def _run(
    cmd: Sequence[str],
    *,
    dry_run: bool = False,
    capture: bool = False,
    timeout: int | None = None,
) -> subprocess.CompletedProcess[str]:
    if dry_run:
        print(f"[dry-run] {_format_cmd(cmd)}")
        return subprocess.CompletedProcess(list(cmd), 0, stdout="", stderr="")
    return subprocess.run(
        list(cmd),
        check=False,
        text=True,
        capture_output=capture,
        timeout=timeout,
    )


def _find_pod(args: argparse.Namespace, selector: str) -> str | None:
    cmd = _kubectl_base(args) + [
        "get",
        "pods",
        "-n",
        args.namespace,
        "-l",
        selector,
        "--field-selector=status.phase=Running",
        "-o",
        "jsonpath={.items[0].metadata.name}",
    ]
    res = _run(cmd, dry_run=False, capture=True, timeout=20)
    if res.returncode != 0:
        return None
    name = (res.stdout or "").strip()
    return name or None


def _resolve_temporal_runner(args: argparse.Namespace) -> tuple[str, str | None]:
    """Return ('local', None) or ('admintools', pod_name)."""
    if args.mode == "local":
        return ("local", None)
    if args.dry_run:
        if args.mode == "admintools":
            return ("admintools", "<admintools-pod>")
        return ("local", None) if shutil.which("temporal") else ("admintools", "<admintools-pod>")
    if args.mode == "admintools":
        pod = _find_pod(args, DEFAULT_ADMINTOOLS_SELECTOR)
        if not pod:
            raise RuntimeError(
                f"No running admintools pod found in namespace '{args.namespace}' "
                f"(selector: {DEFAULT_ADMINTOOLS_SELECTOR})"
            )
        return ("admintools", pod)
    # auto mode: prefer admintools inside cluster unless local address explicitly set
    pod = _find_pod(args, DEFAULT_ADMINTOOLS_SELECTOR)
    if pod:
        return ("admintools", pod)
    if shutil.which("temporal"):
        return ("local", None)
    raise RuntimeError(
        f"Neither running admintools pod in '{args.namespace}' nor local 'temporal' binary found."
    )


def _build_temporal_cmd(
    args: argparse.Namespace,
    runner: tuple[str, str | None],
    temporal_args: Sequence[str],
) -> list[str]:
    mode, pod = runner
    addr_args: list[str] = []
    if args.address:
        addr_args = ["--address", args.address]
    elif mode == "admintools":
        addr_args = ["--address", DEFAULT_ADDRESS]

    if mode == "local":
        return ["temporal", *temporal_args, *addr_args]
    assert pod is not None
    return _kubectl_base(args) + [
        "exec",
        "-n",
        args.namespace,
        pod,
        "--",
        "temporal",
        *temporal_args,
        *addr_args,
    ]


def _free_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _scrape_pod_metrics(
    args: argparse.Namespace,
    pod_name: str,
    remote_port: int,
    timeout_sec: int,
) -> tuple[bool, list[str], str]:
    """Port-forward pod_name:remote_port to ephemeral localhost port and GET /metrics."""
    if args.dry_run:
        pf_cmd = _kubectl_base(args) + [
            "port-forward",
            "-n",
            args.namespace,
            f"pod/{pod_name}",
            f"<local-port>:{remote_port}",
        ]
        print(f"[dry-run] {_format_cmd(pf_cmd)} && GET http://127.0.0.1:<local-port>/metrics")
        return (True, [], "dry-run")

    local_port = _free_local_port()
    pf_cmd = _kubectl_base(args) + [
        "port-forward",
        "-n",
        args.namespace,
        f"pod/{pod_name}",
        f"{local_port}:{remote_port}",
    ]
    proc = subprocess.Popen(
        pf_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    url = f"http://127.0.0.1:{local_port}/metrics"
    try:
        deadline = time.monotonic() + timeout_sec
        last_err = "timed out waiting for port-forward"
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                err_out = (proc.stderr.read() if proc.stderr else "").strip()
                return (False, [], f"port-forward exited ({proc.returncode}): {err_out}")
            try:
                with urllib.request.urlopen(url, timeout=3) as resp:
                    if resp.status == 200:
                        body = resp.read().decode("utf-8", errors="replace")
                        return (True, body.splitlines(), "ok")
                    last_err = f"HTTP {resp.status}"
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_err = str(exc)
            time.sleep(0.3)
        return (False, [], last_err)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)


def cmd_status(args: argparse.Namespace) -> int:
    failures = 0
    print("== kubectl context ==")
    ctx = _run(_kubectl_base(args) + ["config", "current-context"], dry_run=args.dry_run)
    if ctx.returncode != 0:
        failures += 1

    print(f"\n== pods (namespace: {args.namespace}) ==")
    pods = _run(
        _kubectl_base(args) + ["get", "pods", "-n", args.namespace, "-o", "wide"],
        dry_run=args.dry_run,
    )
    if pods.returncode != 0:
        failures += 1

    print(f"\n== PodMonitoring (namespace: {args.namespace}) ==")
    pm = _run(
        _kubectl_base(args) + ["get", "podmonitoring", "-n", args.namespace, "-o", "wide"],
        dry_run=args.dry_run,
        capture=not args.dry_run,
    )
    if not args.dry_run:
        if pm.returncode == 0:
            print(pm.stdout, end="")
        else:
            stderr = (pm.stderr or "").strip()
            if "doesn't have a resource type" in stderr or "not found" in stderr.lower():
                print(f"[warn] PodMonitoring CRD unavailable or absent: {stderr}")
            else:
                print(stderr, file=sys.stderr)
                failures += 1

    print("\n== temporal operator cluster health ==")
    try:
        runner = _resolve_temporal_runner(args)
        health = _run(
            _build_temporal_cmd(args, runner, ["operator", "cluster", "health"]),
            dry_run=args.dry_run,
        )
        if health.returncode != 0:
            failures += 1
    except RuntimeError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        failures += 1

    return 1 if failures else 0


def cmd_ui(args: argparse.Namespace) -> int:
    cmd = _kubectl_base(args) + [
        "port-forward",
        "-n",
        args.namespace,
        f"svc/{args.service}",
        f"{args.local_port}:{args.remote_port}",
    ]
    print(f"Forwarding Temporal Web UI (svc/{args.service}:{args.remote_port}) to http://127.0.0.1:{args.local_port}")
    try:
        res = _run(cmd, dry_run=args.dry_run)
        return res.returncode
    except KeyboardInterrupt:
        print("\nStopped port-forward.")
        return 0


def cmd_smoke(args: argparse.Namespace) -> int:
    wf_id = args.workflow_id or f"temporal-fleet-smoke-{int(time.time())}"
    try:
        runner = _resolve_temporal_runner(args)
    except RuntimeError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    wf_ns = args.namespace if args.workflow_namespace is None else args.workflow_namespace
    require_completion = getattr(args, "require_completion", False)
    print(f"== smoke runner: {runner[0]}" + (f" ({runner[1]})" if runner[1] else "") + " ==")

    if require_completion:
        steps: list[tuple[str, list[str]]] = [
            ("cluster health", ["operator", "cluster", "health"]),
            (
                "workflow execute",
                [
                    "workflow",
                    "execute",
                    "--workflow-id",
                    wf_id,
                    "--type",
                    args.type,
                    "--task-queue",
                    args.task_queue,
                    "--namespace",
                    wf_ns,
                    "--execution-timeout",
                    f"{args.timeout_sec}s",
                ],
            ),
        ]
    else:
        steps = [
            ("cluster health", ["operator", "cluster", "health"]),
            (
                "workflow start",
                [
                    "workflow",
                    "start",
                    "--workflow-id",
                    wf_id,
                    "--type",
                    args.type,
                    "--task-queue",
                    args.task_queue,
                    "--namespace",
                    wf_ns,
                    "--execution-timeout",
                    f"{args.timeout_sec}s",
                ],
            ),
            (
                "workflow describe",
                [
                    "workflow",
                    "describe",
                    "--workflow-id",
                    wf_id,
                    "--namespace",
                    wf_ns,
                ],
            ),
            (
                "workflow list",
                [
                    "workflow",
                    "list",
                    "--namespace",
                    wf_ns,
                    "--query",
                    f'WorkflowId="{wf_id}"',
                ],
            ),
        ]

    started = False
    exit_code = 0
    try:
        for label, t_args in steps:
            print(f"\n== {label} ==")
            capture = label == "workflow describe" and not args.dry_run
            res = _run(_build_temporal_cmd(args, runner, t_args), dry_run=args.dry_run, capture=capture)
            if capture and res.stdout:
                print(res.stdout, end="")
            if capture and res.stderr:
                print(res.stderr, end="", file=sys.stderr)
            if res.returncode != 0:
                print(f"[fail] {label} exited {res.returncode}", file=sys.stderr)
                exit_code = res.returncode
                break
            if capture and wf_id not in (res.stdout or ""):
                print(f"[fail] {label} output did not confirm workflow '{wf_id}'", file=sys.stderr)
                exit_code = 1
                break
            if label == "workflow start":
                started = True
    finally:
        if not require_completion and (started or args.dry_run):
            print("\n== workflow terminate (cleanup) ==")
            term_cmd = _build_temporal_cmd(
                args,
                runner,
                [
                    "workflow",
                    "terminate",
                    "--workflow-id",
                    wf_id,
                    "--namespace",
                    wf_ns,
                    "--reason",
                    "temporal_fleet smoke cleanup",
                ],
            )
            term_res = _run(term_cmd, dry_run=args.dry_run)
            if term_res.returncode != 0 and exit_code == 0:
                exit_code = term_res.returncode

    if exit_code == 0:
        if require_completion:
            print(f"\n[pass] smoke workflow '{wf_id}' executed and completed by worker.")
        else:
            print(
                f"\n[pass] server accepted smoke workflow '{wf_id}' and cleaned up "
                "(no worker checked; pass --require-completion to verify worker execution)."
            )
    return exit_code


def cmd_metrics(args: argparse.Namespace) -> int:
    failures = 0
    print(f"== PodMonitoring (namespace: {args.namespace}) ==")
    pm = _run(
        _kubectl_base(args) + ["get", "podmonitoring", "-n", args.namespace, "-o", "wide"],
        dry_run=args.dry_run,
        capture=not args.dry_run,
    )
    if not args.dry_run:
        if pm.returncode == 0:
            print(pm.stdout, end="")
        else:
            print(f"[warn] PodMonitoring check failed: {(pm.stderr or '').strip()}")
            failures += 1

    print("\n== server metrics (:9090/metrics) ==")
    if args.dry_run:
        _scrape_pod_metrics(args, "<server-pod>", 9090, args.timeout_sec)
    else:
        server_pod = _find_pod(args, args.server_selector) or _find_pod(
            args, DEFAULT_SERVER_FALLBACK_SELECTOR
        )
        if not server_pod:
            print(
                f"[fail] No running Temporal server pod matched '{args.server_selector}' "
                f"or '{DEFAULT_SERVER_FALLBACK_SELECTOR}'",
                file=sys.stderr,
            )
            failures += 1
        else:
            ok, lines, detail = _scrape_pod_metrics(args, server_pod, 9090, args.timeout_sec)
            if not ok:
                print(f"[fail] {server_pod}:9090/metrics -> {detail}", file=sys.stderr)
                failures += 1
            else:
                metric_lines = [ln for ln in lines if ln and not ln.startswith("#")]
                has_unprefixed = any(ln.startswith("service_requests") for ln in metric_lines)
                has_prefixed = any(ln.startswith("temporal_service_requests") for ln in metric_lines)
                print(
                    f"[pass] {server_pod}:9090/metrics -> {len(metric_lines)} samples "
                    f"(service_requests={has_unprefixed}, temporal_service_requests={has_prefixed})"
                )
                if not has_prefixed and has_unprefixed:
                    print(
                        "[note] Temporal emits unprefixed 'service_requests' by default "
                        "(check dashboard metric filter alignment)."
                    )

    print("\n== worker metrics (:9091/metrics) ==")
    if args.dry_run:
        _scrape_pod_metrics(args, "<worker-pod>", 9091, args.timeout_sec)
    else:
        worker_pod = _find_pod(args, args.worker_selector)
        if not worker_pod:
            msg = f"No running worker pod matched '{args.worker_selector}' (fleet disabled or absent)"
            if args.require_worker:
                print(f"[fail] {msg}", file=sys.stderr)
                failures += 1
            else:
                print(f"[skip] {msg}")
        else:
            ok, lines, detail = _scrape_pod_metrics(args, worker_pod, 9091, args.timeout_sec)
            if not ok:
                print(f"[fail] {worker_pod}:9091/metrics -> {detail}", file=sys.stderr)
                failures += 1
            else:
                metric_lines = [ln for ln in lines if ln and not ln.startswith("#")]
                print(f"[pass] {worker_pod}:9091/metrics -> {len(metric_lines)} samples")

    return 1 if failures else 0


def cmd_workflow(args: argparse.Namespace) -> int:
    try:
        runner = _resolve_temporal_runner(args)
    except RuntimeError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    action = args.workflow_action
    wf_ns = args.workflow_namespace
    # Temporal CLI 1.x subcommand mapping: history -> `workflow show`, update -> `workflow update execute`
    subcmd = {"history": ["show"], "update": ["update", "execute"]}.get(action, [action])
    t_args = ["workflow", *subcmd, "--namespace", wf_ns]

    if action == "list":
        if args.query:
            t_args.extend(["--query", args.query])
        if args.limit:
            t_args.extend(["--limit", str(args.limit)])
    elif action == "describe":
        t_args.extend(["--workflow-id", args.workflow_id])
        if args.run_id:
            t_args.extend(["--run-id", args.run_id])
    elif action == "query":
        t_args.extend(["--workflow-id", args.workflow_id, "--name", args.name])
        if args.run_id:
            t_args.extend(["--run-id", args.run_id])
        if args.input:
            t_args.extend(["--input", args.input])
    elif action == "update":
        t_args.extend(["--workflow-id", args.workflow_id, "--name", args.name])
        if args.run_id:
            t_args.extend(["--run-id", args.run_id])
        if args.input:
            t_args.extend(["--input", args.input])
    elif action == "cancel":
        t_args.extend(["--workflow-id", args.workflow_id])
        if args.run_id:
            t_args.extend(["--run-id", args.run_id])
        if args.reason:
            t_args.extend(["--reason", args.reason])
    elif action == "history":
        t_args.extend(["--workflow-id", args.workflow_id])
        if args.run_id:
            t_args.extend(["--run-id", args.run_id])

    if args.extra:
        extra = args.extra[1:] if args.extra[0] == "--" else args.extra
        t_args.extend(extra)

    res = _run(_build_temporal_cmd(args, runner, t_args), dry_run=args.dry_run)
    return res.returncode


def _parse_qty_gib(raw: str) -> float:
    """Convert Kubernetes storage quantity string (e.g. '10Gi', '500Mi') to GiB."""
    if not raw:
        return 0.0
    match = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTPE]i?|[kmgtpe])?\s*", raw)
    if not match:
        return 0.0
    value = float(match.group(1))
    unit = match.group(2) or ""
    factors = {
        "": 1.0 / (1024.0**3),
        "Ki": 1.0 / (1024.0**2),
        "Mi": 1.0 / 1024.0,
        "Gi": 1.0,
        "Ti": 1024.0,
        "Pi": 1024.0**2,
        "Ei": 1024.0**3,
        "K": 1000.0 / (1024.0**3),
        "k": 1000.0 / (1024.0**3),
        "M": (1000.0**2) / (1024.0**3),
        "m": (1000.0**2) / (1024.0**3),
        "G": (1000.0**3) / (1024.0**3),
        "g": (1000.0**3) / (1024.0**3),
        "T": (1000.0**4) / (1024.0**3),
        "t": (1000.0**4) / (1024.0**3),
        "P": (1000.0**5) / (1024.0**3),
        "p": (1000.0**5) / (1024.0**3),
        "E": (1000.0**6) / (1024.0**3),
        "e": (1000.0**6) / (1024.0**3),
    }
    return value * factors.get(unit, 0.0)


def _print_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    if not rows:
        print("  (none)")
        return
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(str(cell)))
    fmt = "  " + "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print("  " + "  ".join("-" * w for w in widths))
    for row in rows:
        print(fmt.format(*(str(c) for c in row)))


def cmd_inventory(args: argparse.Namespace) -> int:
    failures = 0
    print("== context & namespace ==")
    ctx = _run(_kubectl_base(args) + ["config", "current-context"], dry_run=args.dry_run)
    if ctx.returncode != 0:
        failures += 1
    print(f"namespace: {args.namespace}")

    print("\n== pods (Spot check: cloud.google.com/gke-spot) ==")
    pod_cmd = _kubectl_base(args) + ["get", "pods", "-n", args.namespace, "-o", "json"]
    pod_res = _run(pod_cmd, dry_run=args.dry_run, capture=not args.dry_run)
    if not args.dry_run:
        if pod_res.returncode != 0:
            print(f"[fail] {(pod_res.stderr or '').strip()}", file=sys.stderr)
            failures += 1
        else:
            items = json.loads(pod_res.stdout or "{}").get("items", [])
            rows: list[list[str]] = []
            for item in items:
                meta = item.get("metadata", {})
                spec = item.get("spec", {})
                status = item.get("status", {})
                cs = status.get("containerStatuses", []) or []
                ready_count = sum(1 for c in cs if c.get("ready"))
                restarts = sum(int(c.get("restartCount", 0)) for c in cs)
                spot = "yes" if (spec.get("nodeSelector") or {}).get("cloud.google.com/gke-spot") == "true" else "no"
                rows.append([
                    meta.get("name", "?"),
                    status.get("phase", "?"),
                    f"{ready_count}/{len(cs)}",
                    str(restarts),
                    spot,
                    spec.get("nodeName", "-"),
                ])
            _print_table(["POD", "PHASE", "READY", "RESTARTS", "SPOT", "NODE"], rows)

    print(f"\n== pvcs (vs {args.ssd_quota_gib:.0f} GiB Free Trial SSD_TOTAL_GB quota) ==")
    pvc_cmd = _kubectl_base(args) + ["get", "pvc", "-n", args.namespace, "-o", "json"]
    pvc_res = _run(pvc_cmd, dry_run=args.dry_run, capture=not args.dry_run)
    if not args.dry_run:
        if pvc_res.returncode != 0:
            print(f"[fail] {(pvc_res.stderr or '').strip()}", file=sys.stderr)
            failures += 1
        else:
            items = json.loads(pvc_res.stdout or "{}").get("items", [])
            pvc_rows: list[list[str]] = []
            total_gib = 0.0
            for item in items:
                meta = item.get("metadata", {})
                spec = item.get("spec", {})
                status = item.get("status", {})
                req_raw = ((spec.get("resources") or {}).get("requests") or {}).get("storage", "0")
                req_gib = _parse_qty_gib(req_raw)
                total_gib += req_gib
                pvc_rows.append([
                    meta.get("name", "?"),
                    status.get("phase", "?"),
                    spec.get("storageClassName", "-"),
                    f"{req_gib:.2f}",
                ])
            _print_table(["PVC", "STATUS", "STORAGE_CLASS", "REQUEST_GIB"], pvc_rows)
            pct = (total_gib / args.ssd_quota_gib * 100.0) if args.ssd_quota_gib > 0 else 0.0
            print(f"  total requested: {total_gib:.2f} GiB / {args.ssd_quota_gib:.2f} GiB ({pct:.1f}%)")
            if pct >= 80.0:
                print(f"  [warn] PVC requests exceed 80% of {args.ssd_quota_gib:.0f} GiB quota")

    print(f"\n== PodMonitoring (namespace: {args.namespace}) ==")
    pm = _run(
        _kubectl_base(args) + ["get", "podmonitoring", "-n", args.namespace, "-o", "wide"],
        dry_run=args.dry_run,
        capture=not args.dry_run,
    )
    if not args.dry_run:
        if pm.returncode == 0:
            print(pm.stdout, end="")
        else:
            stderr = (pm.stderr or "").strip()
            if "doesn't have a resource type" in stderr or "not found" in stderr.lower():
                print(f"[warn] PodMonitoring CRD unavailable or absent: {stderr}")
            else:
                print(f"[fail] {stderr}", file=sys.stderr)
                failures += 1

    if args.cai and not args.project:
        print("[error] --cai requires --project <gcp-project-id>", file=sys.stderr)
        return 1

    if args.project:
        proj = args.project
        print(f"\n== Cloud SQL (project: {proj}) ==")
        sql_cmd = ["gcloud", "sql", "instances", "list", f"--project={proj}", "--format=json"]
        sql_res = _run(sql_cmd, dry_run=args.dry_run, capture=not args.dry_run)
        if not args.dry_run:
            if sql_res.returncode != 0:
                print(f"[warn] Cloud SQL check failed: {(sql_res.stderr or '').strip()}")
                failures += 1
            else:
                items = json.loads(sql_res.stdout or "[]")
                sql_rows = []
                for inst in items:
                    settings = inst.get("settings", {}) or {}
                    ip_cfg = settings.get("ipConfiguration", {}) or {}
                    sql_rows.append([
                        inst.get("name", "?"),
                        inst.get("state", "?"),
                        settings.get("activationPolicy", "?"),
                        settings.get("tier", "?"),
                        ip_cfg.get("sslMode", "requireSsl=" + str(ip_cfg.get("requireSsl", "?"))),
                        str(settings.get("dataDiskSizeGb", "?")),
                    ])
                _print_table(["INSTANCE", "STATE", "ACTIVATION", "TIER", "SSL_MODE", "DISK_GB"], sql_rows)

        print(f"\n== GCS buckets (project: {proj}) ==")
        gcs_cmd = ["gcloud", "storage", "buckets", "list", f"--project={proj}", "--format=json"]
        gcs_res = _run(gcs_cmd, dry_run=args.dry_run, capture=not args.dry_run)
        if not args.dry_run:
            if gcs_res.returncode != 0:
                print(f"[warn] GCS bucket check failed: {(gcs_res.stderr or '').strip()}")
                failures += 1
            else:
                items = json.loads(gcs_res.stdout or "[]")
                gcs_rows = []
                for b in items:
                    b_name = b.get("name", "?")
                    ubla = ((b.get("iam_config") or {}).get("uniform_bucket_level_access") or {}).get("enabled", "?")
                    pap = (b.get("iam_config") or {}).get("public_access_prevention", "?")
                    tag = "temporal" if "temporal" in b_name else "-"
                    gcs_rows.append([b_name, b.get("location", "?"), str(ubla), str(pap), tag])
                _print_table(["BUCKET", "LOCATION", "UBLA", "PAP", "TAG"], gcs_rows)

        print(f"\n== Binary Authorization policy (project: {proj}) ==")
        ba_cmd = ["gcloud", "container", "binauthz", "policy", "export", f"--project={proj}", "--format=json"]
        ba_res = _run(ba_cmd, dry_run=args.dry_run, capture=not args.dry_run)
        if not args.dry_run:
            if ba_res.returncode != 0:
                print(f"[warn] BinAuthz check failed: {(ba_res.stderr or '').strip()}")
                failures += 1
            else:
                policy = json.loads(ba_res.stdout or "{}")
                default_rule = policy.get("defaultAdmissionRule", {}) or {}
                patterns = policy.get("admissionWhitelistPatterns", []) or []
                print(
                    f"  evaluationMode: {default_rule.get('evaluationMode', '?')} | "
                    f"enforcementMode: {default_rule.get('enforcementMode', '?')} | "
                    f"allowlistPatterns: {len(patterns)}"
                )

        if args.cai:
            print(f"\n== Cloud Asset Inventory (billable resources, project: {proj}) ==")
            cai_cmd = [
                "gcloud",
                "asset",
                "search-all-resources",
                f"--scope=projects/{proj}",
                f"--asset-types={CAI_BILLABLE_TYPES}",
                "--format=json",
            ]
            cai_res = _run(cai_cmd, dry_run=args.dry_run, capture=not args.dry_run)
            if not args.dry_run:
                if cai_res.returncode != 0:
                    print(f"[warn] CAI query failed: {(cai_res.stderr or '').strip()}")
                    failures += 1
                else:
                    items = json.loads(cai_res.stdout or "[]")
                    counts: dict[str, int] = {}
                    asset_rows: list[list[str]] = []
                    for a in items:
                        atype = a.get("assetType", "?")
                        counts[atype] = counts.get(atype, 0) + 1
                        asset_rows.append([
                            atype,
                            a.get("displayName") or a.get("name", "?").rsplit("/", 1)[-1],
                            a.get("state", "-"),
                            a.get("location", "-"),
                        ])
                    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"
                    print(f"  summary: {summary}")
                    _print_table(["ASSET_TYPE", "NAME", "STATE", "LOCATION"], asset_rows)

    return 1 if failures else 0


def cmd_up(args: argparse.Namespace) -> int:
    cloudsql = "true" if args.cloudsql == "on" else "false"
    bucket = "true" if args.artifacts_bucket == "on" else "false"
    fleet = "true" if args.fleet == "on" else "false"
    repo = args.repo_dir

    print("# PROPOSE-ONLY: review before executing. temporal_fleet.py never runs apply.")
    print(f"cd {shlex.quote(repo)}")
    print()
    print("# 1. Terraform plan (ephemeral GCP Temporal workload toggles)")
    print("terraform -chdir=workspaces/gcp plan -input=false \\")
    print("  -var-file=../../config/project.tfvars \\")
    print("  -var-file=envs/dev.tfvars \\")
    print('  -var="enable_gcp=true" \\')
    print('  -var="deletion_protection=false" \\')
    print(f'  -var="enable_temporal_cloudsql={cloudsql}" \\')
    print(f'  -var="enable_temporal_artifacts_bucket={bucket}" \\')
    print('  -var="enable_temporal_binauthz_allowlist=true" \\')
    print('  -var="enable_temporal_observability=true" \\')
    print("  -out=tfplan")
    print("# After explicit human approval of tfplan:")
    print("# terraform -chdir=workspaces/gcp apply tfplan")
    print()
    print("# 2. Render platform Helm values (populates registry/image names from Terraform output)")
    print("./bin/render_platform_values.sh gcp > /tmp/platform-values-gcp.yaml")
    print("helm template test-release gitops-platform/ \\")
    print("  -f gitops-platform/values.yaml \\")
    print("  -f /tmp/platform-values-gcp.yaml \\")
    print("  --set apps.temporal.enabled=true \\")
    print("  --set apps.temporal-monitoring.enabled=true \\")
    print(f"  --set apps.temporal-fleet.enabled={fleet} >/dev/null")
    print()
    print("# 3. Apply GMP PodMonitoring + optional worker fleet manifests")
    print("kubectl apply -k gitops-platform/fleet/apps/addons/temporal-monitoring/")
    if args.fleet == "on":
        print("# Worker image comes from ArgoCD/rendered values; apply kustomization only after setting image")
        print("kubectl apply -k gitops-platform/fleet/apps/temporal-fleet/")
    print()
    print("# 4. Verify fleet health")
    print("python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py status")
    print("python3 .agent/skills/skill-temporal/scripts/temporal_fleet.py metrics")
    return 0


def cmd_down(args: argparse.Namespace) -> int:
    repo = args.repo_dir
    ns = shlex.quote(args.namespace)
    print("# CONFIRM REQUIRED: destructive teardown commands printed ONLY (never auto-executed).")
    print("# Verify kubectl context and non-prod project before running any command below.")
    print(f"cd {shlex.quote(repo)}")
    print()
    print("# 1. Remove ephemeral worker fleet and GMP PodMonitoring (preserves temporal namespace and server)")
    print("kubectl delete -f gitops-platform/fleet/apps/temporal-fleet/worker-deployment.yaml --ignore-not-found")
    print("kubectl delete -f gitops-platform/fleet/apps/temporal-fleet/omes-stress-job.yaml --ignore-not-found")
    print("kubectl delete -f gitops-platform/fleet/apps/temporal-fleet/network-policy.yaml --ignore-not-found")
    print("kubectl delete -k gitops-platform/fleet/apps/addons/temporal-monitoring/ --ignore-not-found")
    print()
    print("# 2. Uninstall Temporal Helm release (if installed imperatively)")
    print(f"helm uninstall temporal --namespace {ns}")
    if args.include_infra:
        print()
        print("# 3. Plan full GCP teardown (requires explicit USER confirmation)")
        print(
            "# Match any active Temporal toggle -var flags used during apply "
            "(cloudsql/bucket/binauthz/observability)."
        )
        print("terraform -chdir=workspaces/gcp plan -destroy \\")
        print("  -var-file=../../config/project.tfvars \\")
        print("  -var-file=envs/dev.tfvars \\")
        print('  -var="enable_gcp=true" \\')
        print('  -var="deletion_protection=false" \\')
        print("  -out=tfdestroy.plan")
        print("# After explicit human approval of tfdestroy.plan:")
        print("# terraform -chdir=workspaces/gcp apply tfdestroy.plan")
    else:
        print()
        print("# 3. Re-run with --include-infra to also print Terraform destroy-plan commands.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="temporal_fleet.py",
        description=(
            "Operator CLI for the ephemeral Temporal fleet on GKE Autopilot. "
            "`up` and `down` print commands only; never runs terraform apply/destroy."
        ),
    )
    parser.add_argument(
        "--namespace",
        default=os.environ.get("TEMPORAL_K8S_NAMESPACE", DEFAULT_NAMESPACE),
        help=f"Kubernetes namespace hosting Temporal (default: {DEFAULT_NAMESPACE})",
    )
    parser.add_argument(
        "--kubeconfig",
        default=None,
        help="Optional kubeconfig path (defaults to KUBECONFIG env or kubectl default)",
    )
    parser.add_argument(
        "--context",
        default=None,
        help="Optional kubectl context name",
    )
    parser.add_argument(
        "--address",
        default=None,
        help=f"Temporal frontend gRPC address (admintools default: {DEFAULT_ADDRESS})",
    )
    parser.add_argument(
        "--mode",
        choices=("auto", "admintools", "local"),
        default="auto",
        help="Execution mode for temporal CLI commands (default: auto)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print exact commands without executing them",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Check context, pods, PodMonitoring, and cluster health")
    p_status.set_defaults(func=cmd_status)

    p_ui = sub.add_parser("ui", help="Port-forward Temporal Web UI (local :8233 -> svc :8080)")
    p_ui.add_argument("--service", default=DEFAULT_UI_SERVICE, help=f"UI Service name (default: {DEFAULT_UI_SERVICE})")
    p_ui.add_argument(
        "--local-port", type=int, default=DEFAULT_UI_PORT, help=f"Local port (default: {DEFAULT_UI_PORT})"
    )
    p_ui.add_argument(
        "--remote-port",
        type=int,
        default=DEFAULT_UI_REMOTE_PORT,
        help=f"Service target port (default: {DEFAULT_UI_REMOTE_PORT})",
    )
    p_ui.set_defaults(func=cmd_ui)

    p_smoke = sub.add_parser("smoke", help="Run health + start/describe/list/terminate smoke workflow")
    p_smoke.add_argument("--workflow-id", default=None, help="Override smoke workflow ID")
    p_smoke.add_argument("--type", default="SmokeWorkflow", help="Workflow type name (default: SmokeWorkflow)")
    p_smoke.add_argument("--task-queue", default="smoke-tq", help="Task queue name (default: smoke-tq)")
    p_smoke.add_argument("--workflow-namespace", default="default", help="Temporal namespace (default: default)")
    p_smoke.add_argument("--timeout-sec", type=int, default=15, help="Execution timeout in seconds (default: 15)")
    p_smoke.add_argument(
        "--require-completion",
        action="store_true",
        help="Run `workflow execute` and fail unless a worker completes the workflow",
    )
    p_smoke.set_defaults(func=cmd_smoke)

    p_metrics = sub.add_parser("metrics", help="Check :9090 server, :9091 worker metrics, and PodMonitoring")
    p_metrics.add_argument("--server-selector", default=DEFAULT_SERVER_SELECTOR, help="Label selector for server pod")
    p_metrics.add_argument("--worker-selector", default=DEFAULT_WORKER_SELECTOR, help="Label selector for worker pod")
    p_metrics.add_argument("--timeout-sec", type=int, default=10, help="Port-forward scrape timeout in seconds")
    p_metrics.add_argument("--require-worker", action="store_true", help="Fail if worker fleet pod is absent")
    p_metrics.set_defaults(func=cmd_metrics)

    p_wf = sub.add_parser("workflow", help="Wrap temporal workflow subcommands")
    p_wf.add_argument("--workflow-namespace", default="default", help="Temporal namespace (default: default)")
    wf_sub = p_wf.add_subparsers(dest="workflow_action", required=True)

    wf_list = wf_sub.add_parser("list", help="List workflows")
    wf_list.add_argument("--query", default=None, help="Visibility list filter query")
    wf_list.add_argument("--limit", type=int, default=20, help="Max results (default: 20)")
    wf_list.add_argument("extra", nargs=argparse.REMAINDER, help="Extra flags after --")
    wf_list.set_defaults(func=cmd_workflow)

    for action in ("describe", "history"):
        pw = wf_sub.add_parser(action, help=f"{action.capitalize()} a workflow execution")
        pw.add_argument("-w", "--workflow-id", required=True, help="Workflow ID")
        pw.add_argument("--run-id", default=None, help="Optional Run ID")
        pw.add_argument("extra", nargs=argparse.REMAINDER, help="Extra flags after --")
        pw.set_defaults(func=cmd_workflow)

    for action in ("query", "update"):
        pw = wf_sub.add_parser(action, help=f"Send a {action} to a workflow execution")
        pw.add_argument("-w", "--workflow-id", required=True, help="Workflow ID")
        pw.add_argument("--name", required=True, help=f"{action.capitalize()} handler name")
        pw.add_argument("--run-id", default=None, help="Optional Run ID")
        pw.add_argument("--input", default=None, help="Optional JSON input payload")
        pw.add_argument("extra", nargs=argparse.REMAINDER, help="Extra flags after --")
        pw.set_defaults(func=cmd_workflow)

    wf_cancel = wf_sub.add_parser("cancel", help="Request cancellation of a workflow execution")
    wf_cancel.add_argument("-w", "--workflow-id", required=True, help="Workflow ID")
    wf_cancel.add_argument("--run-id", default=None, help="Optional Run ID")
    wf_cancel.add_argument("--reason", default=None, help="Optional cancellation reason")
    wf_cancel.add_argument("extra", nargs=argparse.REMAINDER, help="Extra flags after --")
    wf_cancel.set_defaults(func=cmd_workflow)

    p_inv = sub.add_parser("inventory", help="Read-only single-pane inventory (pods/Spot/PVCs/PodMonitoring/GCP)")
    p_inv.add_argument(
        "--ssd-quota-gib",
        type=float,
        default=DEFAULT_SSD_QUOTA_GIB,
        help=f"SSD quota denominator in GiB (default: {DEFAULT_SSD_QUOTA_GIB:.0f})",
    )
    p_inv.add_argument(
        "--project",
        default=None,
        help="Optional GCP project ID for Cloud SQL, GCS, and BinAuthz inventory",
    )
    p_inv.add_argument(
        "--cai",
        action="store_true",
        help="Include Cloud Asset Inventory billable resource summary (requires --project)",
    )
    p_inv.set_defaults(func=cmd_inventory)

    p_up = sub.add_parser("up", help="Print managed-cloud-infra Terraform/Helm commands to spin up fleet")
    p_up.add_argument("--repo-dir", default="projects/managed-cloud-infra", help="Path to managed-cloud-infra")
    p_up.add_argument("--cloudsql", choices=("on", "off"), default="off", help="Toggle Cloud SQL PG16 (default: off)")
    p_up.add_argument(
        "--artifacts-bucket",
        choices=("on", "off"),
        default="off",
        help="Toggle GCS artifacts bucket (default: off)",
    )
    p_up.add_argument(
        "--fleet", choices=("on", "off"), default="on", help="Toggle worker fleet manifests (default: on)"
    )
    p_up.set_defaults(func=cmd_up)

    p_down = sub.add_parser("down", help="Print teardown commands for ephemeral Temporal fleet (never executes)")
    p_down.add_argument("--repo-dir", default="projects/managed-cloud-infra", help="Path to managed-cloud-infra")
    p_down.add_argument(
        "--include-infra",
        action="store_true",
        help="Also print Terraform destroy-plan commands (requires explicit confirmation)",
    )
    p_down.set_defaults(func=cmd_down)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
