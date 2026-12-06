"""Opt-in, isolated eight-project capacity fixture; never uses a live journal.

Budgets are fixed before launch: read p95 <1s, ingest p95 <2s, zero lost/double
commits, receiver RSS <512 MiB. These qualify this fixture on recorded hardware,
not sustained production or an untested deployment. The receiver is a child of
this command and is always stopped; no project/service registry is touched.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import platform
import socket
import subprocess
import sys
import threading
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def declaration(n):
    namespace = f"capacity-{n}"
    roster = [{"seat": f"team.seat-{i}", "team": "team", "runtime": "codex"} for i in range(32)]
    return {"id": namespace, "display_name": namespace,
            "config": {"version": "1.1.0", "namespace": namespace, "project_id": namespace,
                       "title": "Synthetic capacity fixture", "ttl_seconds": 30, "roster": roster,
                       "bindings": {f"node-{i}": row["seat"] for i, row in enumerate(roster)}}}


def payload(n, observed):
    def attr(k, v): return {"key": k, "value": {"stringValue": v}}
    metrics = []
    for name, labels, selected in (("openrig.seat.presence", ["running", "exited", "stopped", "detached", "unknown"], "running"),
                                   ("openrig.seat.activity", ["working", "idle", "needs-input", "unknown"], "working"),
                                   ("openrig.seat.needs_input", [None], None)):
        points = []
        for node in range(8):
            for label in labels:
                attributes = [attr("openrig.seat.node_id", f"node-{node}"), attr("openrig.seat.runtime", "codex")]
                if label is not None:
                    attributes.append(attr("openrig.seat.status" if name.endswith("presence") else "openrig.seat.state", label))
                points.append({"attributes": attributes, "timeUnixNano": str(observed),
                               "asInt": "1" if label is not None and label == selected else "0"})
        metrics.append({"name": name, "gauge": {"dataPoints": points}})
    return {"resourceMetrics": [{"resource": {"attributes": [attr("service.name", "openrig-telemetry-exporter"),
              attr("service.instance.id", f"capacity-instance-{n}"), attr("openrig.source.namespace", f"capacity-{n}")]},
              "scopeMetrics": [{"scope": {"name": "openrig.telemetry.metrics", "version": "1"}, "metrics": metrics}]}]}


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, int((len(ordered) - 1) * fraction)))] if ordered else None


def qualify(directory, seconds=60):
    if not 10 <= seconds <= 600:
        raise ValueError("duration must be 10–600 seconds")
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    config_path = directory / "registry.json"
    config_path.write_text(json.dumps({"version": "1.0.0", "namespaces": [declaration(i) for i in range(8)]}))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    log = (directory / "receiver.log").open("wb")
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools/sentinel.py"), "serve-namespaces", "--registry", str(config_path),
                             "--data-dir", str(directory / "data"), "--port", str(port)], stdout=log, stderr=log)
    base = f"http://127.0.0.1:{port}"
    reads, writes, errors, peaks, cpu = [], [], [], [], []
    stop = threading.Event()

    def request(path, body=None):
        content = None if body is None else json.dumps(body).encode()
        req = Request(base + path, data=content, headers={"Content-Type": "application/json"} if body else {})
        with urlopen(req, timeout=3) as res: return json.load(res)

    def viewer(n):
        while not stop.is_set():
            started = time.perf_counter()
            try:
                value = request(f"/api/v2/namespaces/capacity-{n}/snapshot")
                if value["observation"]["mode"] != "observed": raise ValueError("unexpected projection")
                reads.append(time.perf_counter() - started)
            except Exception as error: errors.append(type(error).__name__)
            stop.wait(0.5)

    report = {"schema_version": "sentinel.capacity-fixture/1", "scope": "isolated_synthetic_http_workload",
              "workload": {"projects": 8, "declared_agents": 256, "active_agents": 64, "viewers": 8,
                           "sample_interval_seconds": 5, "viewer_interval_seconds": 0.5, "duration_seconds": seconds},
              "budgets": {"read_p95_seconds": 1, "ingest_p95_seconds": 2, "lost_records": 0, "duplicate_records": 0, "rss_bytes": 512 * 1024**2},
              "environment": {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version},
              "source": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/"tools").glob("*.py")}}
    try:
        deadline = time.monotonic() + 10
        while True:
            try: request("/api/v1/namespaces"); break
            except (OSError, URLError):
                if proc.poll() is not None or time.monotonic() > deadline: raise RuntimeError("fixture receiver unavailable")
                time.sleep(0.05)
        started = time.monotonic(); frames = 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(viewer, n) for n in range(8)]
            try:
                while time.monotonic() - started < seconds:
                    frame_time = time.monotonic(); observed = time.time_ns() - 1_000_000
                    for n in range(8):
                        body = payload(n, observed); before = time.perf_counter()
                        request(f"/namespaces/capacity-{n}/v1/metrics", body)
                        writes.append(time.perf_counter() - before)
                        # Retransmission must not commit a second set of rows.
                        request(f"/namespaces/capacity-{n}/v1/metrics", body)
                    frames += 1
                    resource = subprocess.run(["ps", "-o", "rss=,pcpu=", "-p", str(proc.pid)], capture_output=True, text=True, check=True).stdout.split()
                    if len(resource)==2 and resource[0].isdecimal():
                        peaks.append(int(resource[0])*1024);cpu.append(float(resource[1]))
                    stop.wait(min(max(0, 5 - (time.monotonic() - frame_time)), max(0, seconds - (time.monotonic() - started))))
            finally:
                stop.set()
                for future in futures: future.result(timeout=5)
        committed = sum(request(f"/api/v1/namespaces/capacity-{n}/status")["record_count"] for n in range(8))
        expected = frames * 8 * 8 * 10
        report.update({"frames": frames, "expected_records": expected, "committed_records": committed,
                       "read_requests": len(reads), "write_requests": len(writes), "errors": errors,
                       "read_p50_seconds": percentile(reads, .5), "read_p95_seconds": percentile(reads, .95),
                       "ingest_p95_seconds": percentile(writes, .95), "receiver_peak_rss_bytes": max(peaks) if peaks else None,
                       "receiver_peak_sampled_cpu_percent": max(cpu) if cpu else None,
                       "journal_bytes": sum(p.stat().st_size for p in (directory/"data").rglob("*") if p.is_file()),
                       "elapsed_seconds": time.monotonic() - started})
        report["passed"] = bool(not errors and committed == expected and reads and writes and peaks and
                                 report["read_p95_seconds"] < 1 and report["ingest_p95_seconds"] < 2 and max(peaks) < 512*1024**2)
        return report
    except Exception as error:
        report.update(passed=False, failure_type=type(error).__name__, errors=errors,
                      read_requests=len(reads), write_requests=len(writes),
                      receiver_exit_before_cleanup=proc.poll())
        raise
    finally:
        stop.set(); proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait(timeout=5)
        log.close()
        report["fixture_receiver_stopped"] = proc.poll() is not None
        (directory / "capacity.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    result = qualify(args.work_dir, args.seconds)
    print(json.dumps({k: result[k] for k in ("passed", "committed_records", "read_p95_seconds", "ingest_p95_seconds", "receiver_peak_rss_bytes")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__": raise SystemExit(main())
