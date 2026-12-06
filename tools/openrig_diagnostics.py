"""Read-only, explicitly targeted OpenRig telemetry diagnostics.

This does not invoke OpenRig doctor, run shell checks, start a daemon or assert
fleet health. Every request goes to the same selected origin.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def target_origin(explicit=None, environment=None):
    env = os.environ if environment is None else environment
    value = explicit or env.get("OPENRIG_URL")
    if not value:
        raise ValueError("supply --source or OPENRIG_URL; no inferred daemon target")
    u = urlsplit(value)
    if (u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password
            or u.query or u.fragment or u.path not in {"", "/"}):
        raise ValueError("source must be an explicit HTTP(S) origin")
    if u.scheme == "http" and u.hostname not in {"127.0.0.1", "::1", "localhost"}:
        raise ValueError("remote diagnostic requests require HTTPS")
    try:
        u.port
    except ValueError:
        raise ValueError("invalid source port") from None
    return value.rstrip("/")


def summarize(checks):
    statuses = [c["status"] for c in checks]
    return "failed" if "fail" in statuses else "incomplete" if any(s != "pass" for s in statuses) else "passed"


def inspect(source, *, fetch=None, token_env=None):
    source = target_origin(source)
    if token_env is not None and (not token_env.isidentifier() or not token_env.isascii()):
        raise ValueError("invalid credential reference")
    token = os.environ.get(token_env) if token_env else None
    if token_env and (not token or len(token) > 8192 or any(ord(c) < 33 or ord(c) > 126 for c in token)):
        raise ValueError("credential reference unavailable")
    opener = build_opener(NoRedirect())

    def network(path):
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        with opener.open(Request(source + path, headers=headers), timeout=2) as response:
            if response.headers.get_content_type() != "application/json":
                raise ValueError("unexpected response type")
            data = response.read(128 * 1024 + 1)
            if len(data) > 128 * 1024:
                raise ValueError("response bound exceeded")
            return json.loads(data)

    read = fetch or network
    checks = []
    version = None
    for name, path in (("endpoint", "/healthz"), ("producer_version", "/api/health-summary/version"),
                       ("finite_telemetry", "/api/telemetry/v1/queue-transitions?start=latest&limit=1")):
        status, reason = "fail", "source_unavailable"
        try:
            value = read(path)
            if not isinstance(value, dict):
                raise ValueError()
            if name == "endpoint":
                status, reason = "pass", "endpoint_responded_not_fleet_health"
            elif name == "producer_version":
                version = value.get("version") if isinstance(value.get("version"), str) and len(value["version"]) <= 32 else None
                status, reason = ("pass", "reviewed_source_version") if version == "0.7.21" else ("warn", "source_version_unqualified")
            else:
                valid = value.get("schemaVersion") == 1 and value.get("stream") == "queue-transitions" and isinstance(value.get("source"), dict)
                status, reason = ("pass", "finite_envelope_available") if valid else ("fail", "source_contract_mismatch")
        except Exception:
            # Raw source errors, bodies and credential-bearing URLs never become evidence.
            pass
        checks.append({"name": name, "status": status, "reason": reason})
    return {"schema_version": "sentinel.openrig-diagnostics/1", "target": source,
            "observed_ns": str(time.time_ns()), "source_version": version,
            "result": summarize(checks), "checks": checks, "fleet_activity": "not_assessed",
            "task_acceptance": "not_assessed", "upstream_doctor_invoked": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source")
    parser.add_argument("--token-env", help="Optional environment reference; never the credential value")
    args = parser.parse_args()
    try:
        result = inspect(target_origin(args.source), token_env=args.token_env)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["result"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
