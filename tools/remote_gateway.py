"""Optional authenticated HTTPS gateway for Sentinel's loopback receiver.

This application never proxies OpenRig, discovers hosts, starts a backend, or
changes its configuration. Run one worker: opaque sessions are memory-only and
restart revokes them. Authlib implements the OIDC code/PKCE/token validation flow.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import asynccontextmanager
import hashlib
import hmac
import html
import json
import logging
import os
from pathlib import Path
import re
import secrets
import time
from urllib.parse import parse_qs, urlsplit

import httpx2 as httpx
from authlib.integrations.starlette_client import OAuth
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route

try:
    from . import access_policy as policy_module
    from . import sentinel
except ImportError:
    import access_policy as policy_module
    import sentinel

VERSION = "sentinel.gateway-config/1"
COOKIE = "__Host-sentinel"
SLUG = policy_module.SLUG
SAFE_HEADERS = {"content-type", "content-security-policy"}
ASSETS = {"/assets/sentinel.css", "/assets/namespaces.css", "/assets/namespaces.js", "/assets/sentinel-elements.js", "/assets/live-adapter.js"}
READS = {
    "v1": {"status", "roster", "snapshot", "history", "events", "project-view"},
    "v2": {"snapshot", "intake", "events"},
    "v3": {"coverage", "evidence", "hooks", "events"},
    "v4": {"tasks", "task-history", "metric-details", "fleet", "fleet-history", "recovery", "recovery-history", "archive"},
}
PROJECT_READS = {("v1", "roster"), ("v1", "project-view"), ("v3", "evidence"), ("v3", "hooks"), ("v4", "tasks"), ("v4", "task-history"), ("v4", "recovery"), ("v4", "recovery-history")}
LOG = logging.getLogger("sentinel.gateway.audit")


def validate_config(value):
    """All issuer endpoints are operator-authored HTTPS, never token-discovered."""
    try:
        required = {"schema_version", "public_origin", "backend_url", "policy_file", "providers"}
        if not isinstance(value, dict) or not required <= set(value) or set(value) - required - {"limits"} or value["schema_version"] != VERSION:
            raise ValueError()
        public = urlsplit(value["public_origin"])
        if public.scheme != "https" or not public.hostname or public.username or public.password or public.path or public.query or public.fragment or public.netloc != public.netloc.lower():
            raise ValueError()
        if public.port is not None and not 1 <= public.port <= 65535:
            raise ValueError()
        backend = urlsplit(value["backend_url"])
        if backend.scheme != "http" or backend.hostname != "127.0.0.1" or not backend.port or backend.username or backend.password or backend.path or backend.query or backend.fragment:
            raise ValueError()
        if not Path(value["policy_file"]).is_absolute():
            raise ValueError()
        if not isinstance(value["providers"], list) or not 1 <= len(value["providers"]) <= 16:
            raise ValueError()
        ids = set()
        for provider in value["providers"]:
            if not isinstance(provider, dict) or set(provider) != {"id", "issuer", "client_id", "client_secret_env", "authorization_endpoint", "token_endpoint", "jwks_uri"}:
                raise ValueError()
            if not SLUG.fullmatch(provider["id"]) or provider["id"] in ids:
                raise ValueError()
            ids.add(provider["id"])
            issuer = urlsplit(provider["issuer"])
            if issuer.scheme != "https" or not issuer.hostname or issuer.username or issuer.password or issuer.query or issuer.fragment or provider["issuer"].endswith("/"):
                raise ValueError()
            for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
                endpoint = urlsplit(provider[key])
                if endpoint.scheme != "https" or endpoint.netloc != issuer.netloc or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment or not endpoint.path.startswith(issuer.path.rstrip("/") + "/") or "/../" in endpoint.path or "%" in endpoint.path:
                    raise ValueError()
            policy_module.text(provider["client_id"], 256)
            if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,127}", provider["client_secret_env"]):
                raise ValueError()
        defaults = {"concurrency": 16, "streams": 4, "requests_per_minute": 120,
                    "body_bytes": 1048576, "response_bytes": 4194304, "request_seconds": 10,
                    "stream_seconds": 30, "send_seconds": 5, "session_idle_seconds": 900,
                    "session_seconds": 28800, "sessions": 1024}
        supplied = value.get("limits", {})
        if not isinstance(supplied, dict) or set(supplied) - set(defaults):
            raise ValueError()
        bounds = {"concurrency": (2, 128), "streams": (1, 32), "requests_per_minute": (5, 10000),
                  "body_bytes": (1024, 2097152), "response_bytes": (4096, 8388608), "request_seconds": (1, 60),
                  "stream_seconds": (1, 120), "send_seconds": (1, 30), "session_idle_seconds": (30, 3600),
                  "session_seconds": (60, 86400), "sessions": (8, 4096)}
        limits = {**defaults, **supplied}
        for key, val in limits.items():
            if type(val) is not int or not bounds[key][0] <= val <= bounds[key][1]:
                raise ValueError()
        if limits["streams"] >= limits["concurrency"] or limits["session_idle_seconds"] > limits["session_seconds"]:
            raise ValueError()
        return {**json.loads(policy_module.canonical(value)), "limits": limits}
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ValueError("invalid gateway configuration") from None


class BoundedStream(httpx.AsyncByteStream):
    def __init__(self, stream, maximum):
        self.stream, self.maximum = stream, maximum

    async def __aiter__(self):
        total = 0
        async for chunk in self.stream:
            total += len(chunk)
            if total > self.maximum:
                raise httpx.DecodingError("upstream response exceeds bound")
            yield chunk

    async def aclose(self):
        await self.stream.aclose()


class BoundedTransport(httpx.AsyncBaseTransport):
    """Bounds OIDC token/JWK and backend response bytes even without length."""
    def __init__(self, transport, maximum):
        self.transport, self.maximum = transport, maximum

    async def handle_async_request(self, request):
        request.headers["Accept-Encoding"] = "identity"
        response = await self.transport.handle_async_request(request)
        if response.headers.get("content-encoding", "identity") != "identity":
            await response.aclose()
            raise httpx.DecodingError("encoded upstream response refused")
        response.stream = BoundedStream(response.stream, self.maximum)
        return response

    async def aclose(self):
        await self.transport.aclose()


class Sessions:
    def __init__(self, limits, clock=time.time):
        self.records = {}; self.limits = limits; self.clock = clock

    def get(self, key, touch=True):
        row = self.records.get(key)
        now = self.clock()
        if row and now < row["expires"] and now - row["seen"] < self.limits["session_idle_seconds"]:
            if touch: row["seen"] = now
            return row
        self.records.pop(key, None)
        return None

    def create(self):
        for key in list(self.records): self.get(key, touch=False)
        if len(self.records) >= self.limits["sessions"]:
            raise ValueError("session capacity reached")
        now = self.clock(); key = secrets.token_urlsafe(32)
        self.records[key] = {"created": now, "seen": now, "expires": now + self.limits["session_seconds"], "data": {"csrf": secrets.token_urlsafe(32)}}
        return key, self.records[key]

    def rotate(self, old, identity):
        self.records.pop(old, None)
        key, row = self.create()
        row["data"]["identity"] = identity
        return key, row


class Boundary:
    """HTTPS/host/header/resource limits independent of forwarded headers."""
    def __init__(self, app, gateway, request_deadline=True):
        self.app, self.gateway = app, gateway
        self.request_deadline=request_deadline
        self.active = 0; self.rates = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        g = self.gateway
        headers = scope.get("headers", [])
        names = [k.lower() for k, _ in headers]
        host = [v.decode("latin1") for k, v in headers if k.lower() == b"host"]
        invalid = (scope.get("scheme") != "https" or host != [urlsplit(g.config["public_origin"]).netloc]
                   or sum(len(k) + len(v) for k, v in headers) > 16384
                   or any(len(v) > 8192 for _, v in headers)
                   or any(names.count(k) > 1 for k in (b"authorization", b"cookie", b"content-length", b"origin", b"host"))
                   or any(k == b"forwarded" or k.startswith(b"x-forwarded-") for k in names)
                   or b"%" in scope.get("raw_path", b"") or len(scope.get("query_string", b"")) > 2048)
        if invalid:
            LOG.info("request_denied action=transport status=403")
            return await JSONResponse({"error": "invalid transport boundary"}, 403)(scope, receive, send)
        origin = dict(headers).get(b"origin")
        if origin is not None and origin.decode("latin1") != g.config["public_origin"]:
            LOG.info("request_denied action=origin status=403")
            return await JSONResponse({"error": "origin denied"}, 403)(scope, receive, send)
        now = time.monotonic(); peer = str(scope.get("client", ("unknown",))[0])[:128]
        if len(self.rates) > 4096:
            self.rates = {k: v for k, v in self.rates.items() if now - v[0] < 60}
        if peer not in self.rates and len(self.rates) >= 4096:
            return await JSONResponse({"error": "request capacity reached"}, 429)(scope, receive, send)
        start, count = self.rates.get(peer, (now, 0))
        if now - start >= 60: start, count = now, 0
        self.rates[peer] = (start, count + 1)
        if count >= g.limits["requests_per_minute"] or self.active >= g.limits["concurrency"]:
            return await JSONResponse({"error": "request capacity reached"}, 429, headers={"Retry-After": "60"})(scope, receive, send)
        self.active += 1
        started = False
        deadline = None
        async def protected_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                if deadline is not None and message['status']==200 and any(k.lower()==b'content-type' and v.startswith(b'text/event-stream') for k,v in message.get('headers',[])):
                    deadline.reschedule(asyncio.get_running_loop().time()+g.limits['stream_seconds']+g.limits['send_seconds'])
                if message["status"] >= 400:
                    LOG.info("request_denied action=%s status=%s", "read" if scope["method"] == "GET" else "write", message["status"])
                retained = [(k, v) for k, v in message.get("headers", []) if k not in {b"cache-control", b"referrer-policy", b"strict-transport-security", b"x-content-type-options", b"x-frame-options"}]
                retained.extend([(b"cache-control", b"no-store"), (b"referrer-policy", b"no-referrer"),
                                 (b"strict-transport-security", b"max-age=31536000"), (b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY")])
                message = dict(message, headers=retained)
            await asyncio.wait_for(send(message), g.limits["send_seconds"])
        try:
            if self.request_deadline:
                async with asyncio.timeout(g.limits['request_seconds']) as deadline:
                    await self.app(scope, receive, protected_send)
            else:
                await self.app(scope, receive, protected_send)
        except (ValueError, OSError, TypeError, KeyError, httpx.HTTPError, asyncio.TimeoutError):
            if not started:
                await JSONResponse({"error": "service unavailable"}, 503)(scope, receive, protected_send)
        finally:
            self.active -= 1


class Gateway:
    def __init__(self, config, *, backend_transport=None, oidc_transport=None, clock=time.time, configure_oidc=True):
        self.config = validate_config(config); self.limits = self.config["limits"]
        self.providers = {p["id"]: p for p in self.config["providers"]}
        self.policy = policy_module.PolicyFile(self.config["policy_file"], self.providers)
        self.sessions = Sessions(self.limits, clock); self.clock = clock; self.active_streams = 0
        timeout = httpx.Timeout(self.limits["request_seconds"], connect=3, pool=1)
        limits = httpx.Limits(max_connections=self.limits["concurrency"], max_keepalive_connections=8)
        self.client = httpx.AsyncClient(base_url=self.config["backend_url"], timeout=timeout, limits=limits, trust_env=False, follow_redirects=False,
                                      transport=BoundedTransport(backend_transport or httpx.AsyncHTTPTransport(limits=limits), self.limits["response_bytes"]))
        self.oauth = OAuth()
        if not configure_oidc:
            return
        for name, provider in self.providers.items():
            secret = os.environ.get(provider["client_secret_env"])
            if not secret or len(secret) > 4096:
                raise ValueError("configured OIDC secret reference unavailable")
            # Explicit metadata avoids discovery/issuer mix-up and untrusted URL fetches.
            self.oauth.register(name, client_id=provider["client_id"], client_secret=secret,
                authorize_url=provider["authorization_endpoint"], access_token_url=provider["token_endpoint"],
                issuer=provider["issuer"], jwks_uri=provider["jwks_uri"], id_token_signing_alg_values_supported=["RS256"],
                client_kwargs={"scope": "openid", "code_challenge_method": "S256", "timeout": timeout, "trust_env": False,
                               "follow_redirects": False,
                               "transport": BoundedTransport(oidc_transport or httpx.AsyncHTTPTransport(), 256 * 1024)})

    def session(self, request):
        key = request.cookies.get(COOKIE, "")
        return key, self.sessions.get(key)

    def principal(self, request, touch=True):
        policy = self.policy.load()
        authorization = request.headers.get("authorization")
        if authorization is not None:
            if request.headers.get("cookie") or not authorization.startswith("Bearer "):
                return policy, None
            return policy, policy.bearer(authorization[7:], self.clock())
        key = request.cookies.get(COOKIE, "")
        row = self.sessions.get(key, touch=touch)
        identity = row["data"].get("identity") if row else None
        if not isinstance(identity, dict): return policy, None
        provider = self.providers.get(identity.get("provider")) if isinstance(identity.get("provider"), str) else None
        if (provider is None or identity.get("issuer") != provider["issuer"]
                or not isinstance(identity.get("subject"), str)
                or type(identity.get("session_version")) is not int):
            return policy, None
        return policy, policy.human(identity["provider"], identity["subject"], identity["session_version"], issuer=identity["issuer"])

    def csrf(self, request, supplied=None):
        _, row = self.session(request)
        expected = row["data"].get("csrf") if row else None
        actual = supplied if supplied is not None else request.headers.get("x-csrf-token")
        return (request.headers.get("origin") == self.config["public_origin"] and isinstance(actual, str)
                and isinstance(expected, str) and hmac.compare_digest(actual, expected))

    def cookie(self, response, key):
        response.set_cookie(COOKIE, key, max_age=self.limits["session_seconds"], secure=True, httponly=True, samesite="lax", path="/")
        return response

    def denied(self, status=403):
        return JSONResponse({"error": "access denied"}, status)

    def unchanged_access(self, request, original, namespace=None, daemon=False):
        policy, current = self.principal(request, touch=False)
        if not current or current["key"] != original["key"] or current["kind"] != original["kind"]:
            return False
        if namespace is None:
            return (current["namespaces"] == original["namespaces"]
                    and current["daemon_namespaces"] == original["daemon_namespaces"])
        return policy.permits(current, namespace, "read", daemon=daemon)

    async def body(self, request):
        if request.headers.get("transfer-encoding") or request.headers.get("content-encoding", "identity") != "identity":
            raise ValueError("unsupported body encoding")
        length = request.headers.get("content-length")
        if length is not None and (not length.isdecimal() or int(length) > self.limits["body_bytes"]):
            raise ValueError("body too large")
        result = bytearray()
        async def read():
            async for chunk in request.stream():
                result.extend(chunk)
                if len(result) > self.limits["body_bytes"]: raise ValueError("body too large")
        await asyncio.wait_for(read(), self.limits["request_seconds"])
        return bytes(result)

    async def backend(self, path, *, method="GET", content=None):
        headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
        if content is not None: headers["Content-Type"] = "application/json"
        async with self.client.stream(method, path, content=content, headers=headers) as response:
            data = await response.aread()
            if len(data) > self.limits["response_bytes"]: raise ValueError("upstream response too large")
            if response.status_code != 200:
                raise ValueError("backend unavailable")
            return json.loads(data, object_pairs_hook=policy_module.strict_object)

    async def login(self, request):
        provider = request.path_params["provider"]
        if provider not in self.providers or request.query_params: return self.denied()
        old, _ = self.session(request)
        self.sessions.records.pop(old, None)
        key, row = self.sessions.create()
        row["expires"] = min(row["expires"], self.clock() + 300)
        row["data"]["login_provider"] = provider
        row["data"]["login_issuer"] = self.providers[provider]["issuer"]
        request.scope["session"] = row["data"]
        response = await self.oauth.create_client(provider).authorize_redirect(request, self.config["public_origin"] + "/auth/callback/" + provider)
        return self.cookie(response, key)

    async def callback(self, request):
        provider = request.path_params["provider"]
        key, row = self.session(request)
        if (provider not in self.providers or row is None or row["data"].get("login_provider") != provider
                or row["data"].get("login_issuer") != self.providers[provider]["issuer"]):
            return self.denied()
        issuer = row["data"]["login_issuer"]
        if any(len(request.query_params.getlist(k)) != 1 for k in request.query_params) or set(request.query_params) - {"code", "state", "session_state", "iss", "error", "error_description"}:
            return self.denied()
        if "iss" in request.query_params and request.query_params["iss"] != issuer:
            self.sessions.records.pop(key, None)
            return self.denied()
        request.scope["session"] = row["data"]
        row["data"].pop("login_provider", None)  # Consume transaction before network I/O.
        row["data"].pop("login_issuer", None)
        try:
            token = await self.oauth.create_client(provider).authorize_access_token(request,
                claims_options={"iss": {"essential": True, "values": [issuer]},
                                "aud": {"essential": True, "values": [self.providers[provider]["client_id"]]}}, leeway=0)
            info = token.get("userinfo")
            if self.sessions.get(key,touch=False) is not row:
                raise ValueError('login transaction no longer active')
            if not info or info.get("iss") != issuer or not isinstance(info.get("sub"), str):
                raise ValueError("invalid identity")
            user = self.policy.load().human(provider, info["sub"], issuer=info["iss"])
            if user is None: raise ValueError("identity not admitted")
            key, _ = self.sessions.rotate(key, {"provider": provider, "issuer": info["iss"], "subject": user["subject"], "session_version": user["session_version"]})
            return self.cookie(RedirectResponse("/", status_code=303), key)
        except Exception:
            # No provider body/token/exception detail is returned or logged.
            self.sessions.records.pop(key, None)
            LOG.info("oidc_callback_denied provider=%s", provider)
            return self.denied()

    async def logout(self, request):
        content = await self.body(request)
        form = parse_qs(content.decode("utf-8"), max_num_fields=2)
        if not self.csrf(request, form.get("csrf", [None])[0]): return self.denied()
        key, _ = self.session(request); self.sessions.records.pop(key, None)
        response = RedirectResponse("/", status_code=303)
        response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        return response

    def page(self, title, content):
        return HTMLResponse("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                            + "<title>" + html.escape(title) + " · Sentinel</title><link rel=stylesheet href=/assets/sentinel.css>"
                            + "<body><main><h1>SENTINEL // " + html.escape(title) + "</h1>" + content + "</main></body></html>",
                            headers={"Content-Security-Policy": "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"})

    async def home(self, request):
        policy, principal = self.principal(request)
        if principal is None:
            links = "".join("<li><a href='/auth/login/" + name + "'>Sign in with " + html.escape(name) + "</a></li>" for name in self.providers)
            return self.page("Sign in", "<p>Sign in to see the projects you can access.</p><ul>" + links + "</ul>")
        if principal["kind"] == "producer": return self.denied()
        entries = await self.registry(principal)
        if not self.unchanged_access(request, principal): return self.denied()
        links = "".join("<li><a href='/view/" + entry["id"] + "'>" + html.escape(entry["display_name"]) + "</a></li>" for entry in entries["namespaces"])
        _, row = self.session(request)
        csrf = html.escape(row["data"]["csrf"]) if row else ""
        admin = "<p><a href='/auth/admin'>Manage access</a></p>" if principal["admin"] else ""
        return self.page("Projects", ("<ul>" + links + "</ul>" if links else "<p>No project access is assigned to this account.</p>") + admin
                         + "<form method=post action=/auth/logout><input type=hidden name=csrf value='" + csrf + "'><button>Sign out</button></form>")

    async def registry(self, principal):
        source = await self.backend("/api/v1/namespaces")
        rows = source.get("namespaces")
        if not isinstance(rows, list): raise ValueError("invalid registry")
        # Forward only the public names required for selection, never config digests.
        result = []
        for entry in rows:
            if isinstance(entry, dict) and entry.get("id") in principal["namespaces"]:
                if not SLUG.fullmatch(entry["id"]) or not isinstance(entry.get("display_name"), str) or not isinstance(entry.get("project_id"), str):
                    raise ValueError("invalid registry")
                result.append({k: entry[k] for k in ("id", "display_name", "project_id")})
        return {"schema_version": "1.0.0", "namespaces": result}

    async def project_view(self, namespace):
        prefix = "/api/v1/namespaces/" + namespace
        roster, snap = await asyncio.gather(self.backend(prefix + "/roster"), self.backend(prefix + "/snapshot"))
        if not isinstance(roster, list) or not isinstance(snap, dict) or not isinstance(snap.get("seats"), list): raise ValueError("invalid project projection")
        # Validate roster and every required typed field before emitting new schema.
        sentinel.roster_index(roster)
        declared = {r["seat"] for r in roster}
        if type(snap.get("ttl_seconds")) is not int or not 10 <= snap["ttl_seconds"] <= 600:
            raise ValueError("invalid project TTL")
        # Bound seat labels are assigned by receiver configuration. No unbound node,
        # queue row, native outbox, global count/cursor or inferred membership escapes.
        seats = [{k: row[k] for k in ("node_id", "seat", "team", "runtime", "presence", "activity", "needs_input", "sample_ns")}
                 for row in snap["seats"] if isinstance(row, dict) and row.get("seat") in declared]
        if len(seats) > 128 or len({row["seat"] for row in seats}) != len(seats):
            raise ValueError("invalid project seat binding")
        for row in seats:
            sentinel.token(row["node_id"]); sentinel.decimal(row["sample_ns"])
            sentinel.enum(row["presence"], sentinel.PRES)
            sentinel.enum(row["activity"], sentinel.ACT)
            sentinel.enum(row["needs_input"], {"yes", "no", "unknown"})
            if row["runtime"] is not None: sentinel.enum(row["runtime"], sentinel.RUNTIME)
            expected = next(entry for entry in roster if entry["seat"] == row["seat"])
            if row["team"] != expected["team"]: raise ValueError("invalid project team")
        return {"schema_version": "sentinel.project-view/1", "namespace": namespace, "roster": roster,
                "seats": seats, "ttl_seconds": snap["ttl_seconds"], "history_completeness": "unknown",
                "excluded_domains": ["unbound_nodes", "daemon_queue", "native_transport", "native_health", "global_cursors"]}

    async def view(self, request):
        namespace = request.path_params["namespace"]
        policy, principal = self.principal(request)
        if not SLUG.fullmatch(namespace) or not policy.permits(principal, namespace, "read"): return self.denied()
        projection = await self.project_view(namespace)
        if not self.unchanged_access(request, principal, namespace): return self.denied()
        rows = "".join("<tr>" + "".join("<td>" + html.escape(str(row[key])) + "</td>" for key in ("seat", "presence", "activity", "needs_input", "sample_ns")) + "</tr>" for row in projection["seats"])
        return self.page(namespace, "<nav><a href='/'>Projects</a> · <a href='/view/" + namespace + "'>Refresh</a></nav>"
            + "<p>Project-bound seat observations. Missing or stale source evidence remains unknown.</p>"
            + "<table><caption>Observed bound seats</caption><thead><tr><th>Seat</th><th>Presence</th><th>Activity</th><th>Needs input</th><th>Source time (ns)</th></tr></thead><tbody>" + rows + "</tbody></table>"
            + ("<p>No bound seat observations have been received.</p>" if not rows else "")
            + "<p>Daemon-wide queue, unbound identities, native health and transport are excluded from this view.</p>"
            + "<p><a href='/api/v3/namespaces/" + namespace + "/evidence'>Independent evidence</a> · <a href='/api/v3/namespaces/" + namespace + "/hooks'>Hook evidence</a> · <a href='/api/v4/namespaces/" + namespace + "/tasks'>Scoped tasks</a></p>")

    async def task_view(self, namespace, resource="tasks", query=""):
        """Explicit root-bound projection: rig events/tenures never escape."""
        if not SLUG.fullmatch(namespace) or resource not in {"tasks", "task-history"}:
            raise ValueError("invalid task projection")
        source = await self.backend("/api/v4/namespaces/" + namespace + "/" + resource + query)
        if not isinstance(source, dict) or source.get("namespace") != namespace:
            raise ValueError("invalid task projection")
        def fields(row, names):
            if not isinstance(row, dict): raise ValueError("invalid task projection")
            return {key: row[key] for key in names.split()}
        def payload(row):
            if row is None: return None
            if row.get("schema_version") != "sentinel.task-evidence/1" or row.get("namespace") != namespace:
                raise ValueError("invalid task projection")
            result = fields(row, "project_id namespace observed_ns state reasons roots")
            result["tasks"] = [fields(task, "id root_id handed_off_from owner_address state created_ns updated_ns claimed_ns proof_status") for task in row["tasks"]]
            result["transitions"] = fields(row["transitions"], "state reason pages has_more")
            result["transitions"]["rows"] = [fields(transition, "id qitem_id state actor_address identity_provenance closure_reason closure_target_id recorded_ns") for transition in row["transitions"]["rows"]]
            return result
        result = fields(source, "project_id namespace scope_revision")
        result["excluded_domains"] = ["rig_events", "rig_tenures"]
        if resource == "tasks":
            if source.get("schema_version") != "sentinel.task-evidence-snapshot/1": raise ValueError("invalid task projection")
            result.update(fields(source, "revision received_ns admission state"))
            result.update(schema_version="sentinel.project-task-view/1", payload=payload(source["payload"]))
        else:
            if source.get("schema_version") != "sentinel.task-evidence-history/1": raise ValueError("invalid task projection")
            result.update(fields(source, "next_after has_more"))
            result.update(schema_version="sentinel.project-task-history/1", rows=[dict(fields(row, "revision received_ns admission"), payload=payload(row["payload"])) for row in source["rows"]])
        return result

    async def admin(self, request):
        policy, principal = self.principal(request)
        if principal is None or principal["kind"] != "human" or not principal["admin"]: return self.denied()
        if request.method == "POST":
            form = parse_qs((await self.body(request)).decode("utf-8"), max_num_fields=3, strict_parsing=True)
            policy, principal = self.principal(request, touch=False)
            if principal is None or principal["kind"] != "human" or not principal["admin"]: return self.denied()
            if set(form) != {"csrf", "revision", "policy"} or any(len(v) != 1 for v in form.values()) or not self.csrf(request, form["csrf"][0]): return self.denied()
            try:
                value = json.loads(form["policy"][0], object_pairs_hook=policy_module.strict_object)
                updated = self.policy.replace(value, int(form["revision"][0]))
                LOG.info("policy_updated revision=%s", updated.revision)
            except (ValueError, TypeError):
                return JSONResponse({"error": "invalid policy or revision conflict"}, 409)
            return RedirectResponse("/auth/admin", 303)
        _, row = self.session(request)
        effective = []
        for user in policy.value["users"]:
            resolved = policy.human(user["provider"], user["subject"], issuer=self.providers[user["provider"]]["issuer"])
            effective.append({"provider": user["provider"], "subject": user["subject"], "enabled": user["enabled"],
                              "direct": user["namespaces"], "teams": user["teams"], "effective": resolved["namespaces"] if resolved else []})
        return self.page("Access", "<p><a href='/'>Projects</a></p><p>Membership and grants are explicit. Increment the revision to apply an update; increment a user's session_version to sign out all their sessions. Removing the last enabled administrator is refused.</p>"
            + "<pre>" + html.escape(json.dumps(effective, indent=2)) + "</pre>"
            + "<form method=post><input type=hidden name=csrf value='" + html.escape(row["data"]["csrf"]) + "'><input type=hidden name=revision value='" + str(policy.revision) + "'>"
            + "<label for=policy>Access policy (credential hashes only)</label><textarea id=policy name=policy rows=30 cols=90>" + html.escape(json.dumps(policy.value, indent=2)) + "</textarea><button>Apply reviewed policy</button></form>")

    async def stream(self, request, path, namespace, daemon):
        if self.active_streams >= self.limits["streams"]: return JSONResponse({"error": "stream capacity reached"}, 429)
        self.active_streams += 1
        deadline = time.monotonic() + self.limits["stream_seconds"]
        upstream = None
        try:
            upstream = await self.client.send(self.client.build_request("GET", path, headers={"Accept": "text/event-stream", "Accept-Encoding": "identity"}), stream=True)
            if upstream.status_code != 200 or upstream.headers.get("content-type", "").split(";")[0] != "text/event-stream":
                await upstream.aclose(); self.active_streams -= 1
                return JSONResponse({"error": "stream unavailable"}, 503)
        except Exception:
            self.active_streams -= 1
            if upstream is not None: await upstream.aclose()
            raise
        async def body():
            pending = None
            try:
                iterator = upstream.aiter_bytes()
                while time.monotonic() < deadline:
                    policy, principal = self.principal(request, touch=False)
                    if not policy.permits(principal, namespace, "read", daemon=daemon): return
                    if pending is None: pending = asyncio.create_task(anext(iterator))
                    ready, _ = await asyncio.wait({pending}, timeout=min(1, max(0, deadline - time.monotonic())))
                    if not ready:
                        yield b": authorization checked\n\n"
                        continue
                    try: chunk = pending.result()
                    except StopAsyncIteration: return
                    pending = None
                    # Recheck after the asynchronous upstream read before releasing bytes.
                    policy, principal = self.principal(request, touch=False)
                    if not policy.permits(principal, namespace, "read", daemon=daemon): return
                    yield chunk
            finally:
                if pending is not None:
                    pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
                await upstream.aclose()
                self.active_streams -= 1
        return StreamingResponse(body(), media_type="text/event-stream")

    async def proxy(self, request):
        path = request.url.path
        if path in ASSETS and request.method == "GET" and not request.query_params:
            response = await self.client.get(path, headers={"Accept-Encoding": "identity"})
            if response.status_code != 200: return Response(status_code=404)
            return Response(response.content, headers={k: v for k, v in response.headers.items() if k in SAFE_HEADERS})
        policy, principal = self.principal(request)
        if principal is None: return self.denied(401)
        if path == "/api/v1/namespaces" and request.method == "GET" and not request.query_params:
            if principal["kind"] == "producer": return self.denied()
            value = await self.registry(principal)
            if not self.unchanged_access(request, principal): return self.denied()
            return JSONResponse(value)
        parts = path.split("/")
        if request.method == "GET" and len(parts) == 6 and parts[:2] == ["", "api"] and parts[3] == "namespaces" and parts[2] in READS and parts[5] in READS[parts[2]] and SLUG.fullmatch(parts[4]):
            version, namespace, resource = parts[2], parts[4], parts[5]
            daemon = (version, resource) not in PROJECT_READS
            if version == "v4" and resource in {"tasks", "task-history"} and namespace in principal["daemon_namespaces"]:
                daemon = True
            if not policy.permits(principal, namespace, "read", daemon=daemon): return self.denied()
            if resource == "project-view":
                if request.query_params: return JSONResponse({"error": "invalid query"}, 400)
                value = await self.project_view(namespace)
                if not self.unchanged_access(request, principal, namespace): return self.denied()
                return JSONResponse(value)
            suffix = ("?" + request.url.query) if request.url.query else ""
            if resource == "events": return await self.stream(request, path + suffix, namespace, daemon)
            if version == "v4" and resource in {"tasks", "task-history"} and namespace not in principal["daemon_namespaces"]:
                value = await self.task_view(namespace, resource, suffix)
            else:
                value = await self.backend(path + suffix)
            policy, principal = self.principal(request, touch=False)
            if not policy.permits(principal, namespace, "read", daemon=daemon): return self.denied()
            return JSONResponse(value)
        if request.method == "POST" and len(parts) == 5 and parts[:2] == ["", "namespaces"] and parts[3] == "v1" and SLUG.fullmatch(parts[2]) and parts[4] in {"logs", "metrics"} and not request.query_params:
            namespace, signal = parts[2], parts[4]
            if request.headers.get("origin") is not None or request.headers.get("sec-fetch-site") is not None or not policy.permits(principal, namespace, "ingest") or signal not in principal["signals"]:
                return self.denied()
            if request.headers.get("content-type", "").split(";")[0] != "application/json": return JSONResponse({"error": "JSON required"}, 415)
            content = await self.body(request)
            try:
                payload = json.loads(content, object_pairs_hook=policy_module.strict_object)
                resources = payload.get("resourceMetrics" if signal == "metrics" else "resourceLogs")
                if not isinstance(resources, list) or not 1 <= len(resources) <= 128: raise ValueError("invalid resource list")
                # Authenticate resources for every separately versioned scope. The
                # backend remains authority for body contracts and task membership.
                for resource in resources:
                    if not isinstance(resource, dict) or sentinel.res_identity(resource, namespace) != principal["source_instance"]:
                        return self.denied()
            except (ValueError, TypeError, KeyError, RecursionError):
                return JSONResponse({"error": "invalid source envelope"}, 400)
            policy, current = self.principal(request, touch=False)
            if not policy.permits(current, namespace, "ingest") or current["sha256"] != principal["sha256"] or current["source_instance"] != principal["source_instance"] or signal not in current["signals"]:
                return self.denied()
            return JSONResponse(await self.backend(path, method="POST", content=content))
        return Response(status_code=404)

    async def close(self):
        await self.client.aclose()
        self.sessions.records.clear()


def create_app(config, **kwargs):
    gateway = Gateway(config, **kwargs)
    @asynccontextmanager
    async def lifespan(app):
        try: yield
        finally: await gateway.close()
    app = Starlette(routes=[Route("/", gateway.home), Route("/auth/login/{provider}", gateway.login),
                           Route("/auth/callback/{provider}", gateway.callback), Route("/auth/logout", gateway.logout, methods=["POST"]),
                           Route("/auth/admin", gateway.admin, methods=["GET", "POST"]), Route("/view/{namespace}", gateway.view),
                           Route("/{path:path}", gateway.proxy, methods=["GET", "POST"])], lifespan=lifespan)
    app.state.gateway = gateway
    app.add_middleware(Boundary, gateway=gateway)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--host", required=True, help="Exact authorized bind address")
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--tls-cert", required=True, type=Path)
    parser.add_argument("--tls-key", required=True, type=Path)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535: parser.error("invalid port")
    config = validate_config(json.loads(policy_module.private_read(args.config), object_pairs_hook=policy_module.strict_object))
    # Restrictive file ownership for the key; certificate is public material.
    policy_module.private_read(args.tls_key, 64 * 1024)
    if not args.tls_cert.is_file(): parser.error("certificate unavailable")
    app = create_app(config)
    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port, ssl_certfile=str(args.tls_cert), ssl_keyfile=str(args.tls_key),
                proxy_headers=False, workers=1, limit_concurrency=config["limits"]["concurrency"],
                timeout_keep_alive=5, h11_max_incomplete_event_size=16384, access_log=False)


if __name__ == "__main__":
    main()
