"""Isolated signed fake-IdP and loopback-backend gateway qualification."""
import copy
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import access_policy as access
from tools import remote_gateway as remote
import httpx2 as httpx
from joserfc import jwt
from joserfc.jwk import RSAKey
from starlette.testclient import TestClient

READER = "r" * 43
PRODUCER = "p" * 43
OWNER = "o" * 43
FOREIGN = "foreign-rig-event-marker"
ISSUER_A = "https://identity.example/realms/a"
ISSUER_B = "https://identity.example/realms/b"


def task_snapshot():
    transition = {"state": "available", "reason": "history_unknown", "pages": 1, "has_more": False, "rows": []}
    task = {"id": "root-a", "root_id": "root-a", "handed_off_from": None, "owner_address": None, "state": "pending",
            "created_ns": None, "updated_ns": None, "claimed_ns": None, "proof_status": "unsupported_by_compact_source"}
    return {"schema_version": "sentinel.task-evidence-snapshot/1", "project_id": "alpha-project", "namespace": "alpha",
            "scope_revision": "a" * 64, "revision": 2, "received_ns": "100", "admission": "current", "state": "available",
            "payload": {"schema_version": "sentinel.task-evidence/1", "project_id": "alpha-project", "namespace": "alpha",
                "observed_ns": "99", "roots": ["root-a"], "tasks": [task], "state": "available", "reasons": [],
                "events": {"rows": [{"text": FOREIGN}]}, "tenures": {"rows": [{"text": FOREIGN}]}, "transitions": transition}}


def credential(name, secret, kind="reader", daemon=False):
    return {"id": name, "kind": kind, "sha256": hashlib.sha256(secret.encode()).hexdigest(), "expires_at": int(time.time()) + 3600,
            "revoked": False, "namespaces": ["alpha"], "daemon_namespaces": ["alpha"] if daemon else [],
            "source_instance": "instance-a" if kind == "producer" else None, "signals": ["metrics"] if kind == "producer" else []}


def policy():
    return {"schema_version": access.VERSION, "revision": 1, "provider_issuers": {"org-a": ISSUER_A}, "namespaces": ["alpha", "beta"],
            "teams": {"readers": {"namespaces": ["alpha"], "daemon_namespaces": []}},
            "users": [{"provider": "org-a", "subject": "subject-a", "enabled": True, "session_version": 1,
                       "namespaces": [], "daemon_namespaces": [], "teams": ["readers"], "admin": True}],
            "credentials": [credential("reader", READER), credential("producer", PRODUCER, "producer"), credential("owner", OWNER, daemon=True)]}


def kv(key, value): return {"key": key, "value": {"stringValue": value}}


def sample(instance="instance-a", namespace="alpha"):
    return {"resourceMetrics": [{"resource": {"attributes": [kv("service.name", "openrig-telemetry-exporter"), kv("service.instance.id", instance), kv("openrig.source.namespace", namespace)]},
        "scopeMetrics": [{"scope": {"name": "openrig.telemetry.metrics", "version": "1"}, "metrics": [{"name": "openrig.seat.needs_input", "gauge": {"dataPoints": [{"attributes": [kv("openrig.seat.node_id", "node-a")], "timeUnixNano": "1", "asInt": "0"}]}}]}]}]}


class PolicyTests(unittest.TestCase):
    def test_private_fifo_is_rejected_without_waiting_for_a_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory).resolve()/'fifo'
            os.mkfifo(path,0o600)
            with self.assertRaises(ValueError):access.private_read(path)

    def test_grants_and_separate_roles(self):
        p = access.Policy(policy(), {"org-a": ISSUER_A})
        user = p.human("org-a", "subject-a", issuer=ISSUER_A)
        self.assertTrue(p.permits(user, "alpha", "read"))
        self.assertFalse(p.permits(user, "beta", "read"))
        self.assertFalse(p.permits(user, "alpha", "read", daemon=True))
        self.assertFalse(p.permits(user, "alpha", "ingest"))
        self.assertIsNone(p.human("org-b", "subject-a", issuer=ISSUER_B))
        self.assertIsNone(p.human("org-a", "subject-a", 2, issuer=ISSUER_A))
        producer = p.bearer(PRODUCER)
        self.assertFalse(p.permits(producer, "alpha", "read"))
        self.assertTrue(p.permits(producer, "alpha", "ingest"))

    def test_expired_revoked_and_unknown_credentials(self):
        value = policy(); value["credentials"][0]["expires_at"] = 1
        value["credentials"][1]["revoked"] = True
        p = access.Policy(value)
        for secret in (READER, PRODUCER, "bad", "z" * 43): self.assertIsNone(p.bearer(secret))

    def test_closed_contract_and_last_admin(self):
        for transform in (lambda p: p.update(unexpected=True), lambda p: p["users"][0].update(admin=False),
                          lambda p: p["credentials"][0].update(sha256="secret"),
                          lambda p: p["teams"]["readers"].update(namespaces=["unknown"])):
            value = policy(); transform(value)
            with self.assertRaises(ValueError): access.Policy(value)

    def test_file_reload_revision_and_mode_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "policy.json"
            path.write_text(json.dumps(policy())); path.chmod(0o600)
            source = access.PolicyFile(path)
            edited = policy(); edited["credentials"][0]["revoked"] = True
            path.write_text(json.dumps(edited))
            with self.assertRaises(ValueError): source.load()
            edited["revision"] = 2; path.write_text(json.dumps(edited))
            self.assertIsNone(source.load().bearer(READER))
            edited["revision"] = 3; source.replace(edited, 2)
            self.assertEqual(source.load().revision, 3)
            path.chmod(0o644)
            with self.assertRaises(ValueError): source.load()


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.directory = Path(self.tmp.name).resolve()
        self.path = self.directory / "policy.json"; self.path.write_text(json.dumps(policy())); self.path.chmod(0o600)
        self.config = {"schema_version": remote.VERSION, "public_origin": "https://sentinel.example", "backend_url": "http://127.0.0.1:8765", "policy_file": str(self.path),
                       "providers": [{"id": "org-a", "issuer": "https://identity.example/realms/a", "client_id": "sentinel-client", "client_secret_env": "SENTINEL_TEST_OIDC_SECRET",
                                      "authorization_endpoint": "https://identity.example/realms/a/authorize", "token_endpoint": "https://identity.example/realms/a/token", "jwks_uri": "https://identity.example/realms/a/keys"}],
                       "limits": {"stream_seconds": 1}}
        self.key = RSAKey.generate_key(2048, private=True, parameters={"kid": "test-key"})
        self.realm_keys = {"org-a": self.key}
        self.backend_calls = []; self.oidc_calls = []; self.nonce = None; self.challenge = None; self.bad_claim = None
        self.env = patch.dict(os.environ, {"SENTINEL_TEST_OIDC_SECRET": "test-client-secret"}); self.env.start()
        self.app = remote.create_app(self.config, backend_transport=httpx.MockTransport(self.backend), oidc_transport=httpx.MockTransport(self.oidc))
        self.client = TestClient(self.app, base_url=self.config["public_origin"], follow_redirects=False)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None); self.env.stop(); self.tmp.cleanup()

    def backend(self, request):
        self.backend_calls.append(request)
        self.assertEqual(request.url.host, "127.0.0.1")
        self.assertNotIn("authorization", request.headers); self.assertNotIn("cookie", request.headers)
        path = request.url.path
        if path == "/assets/sentinel.css": return httpx.Response(200, text="body{color:#111}", headers={"content-type": "text/css"})
        if path == "/api/v1/namespaces": return httpx.Response(200, json={"schema_version": "1.0.0", "namespaces": [{"id": n, "display_name": n.title(), "project_id": n + "-project", "config_digest": "private"} for n in ("alpha", "beta")]})
        if path.endswith("/roster"): return httpx.Response(200, json=[{"seat": "team.lead", "team": "team", "runtime": "codex"}])
        if path.endswith("/snapshot"):
            row = {"node_id": "node-a", "seat": "team.lead", "team": "team", "runtime": "codex", "presence": "running", "activity": "working", "needs_input": "no", "sample_ns": "1"}
            return httpx.Response(200, json={"cursor": 99, "ttl_seconds": 60, "recent": [{"name": "private-daemon-queue"}], "seats": [row, dict(row, node_id="unbound", seat=None)]})
        if path.endswith("/events"): return httpx.Response(200, text="event: change\ndata: {}\n\n", headers={"content-type": "text/event-stream"})
        if request.method == "POST": return httpx.Response(200, json={})
        return httpx.Response(200, json={"namespace": "alpha", "available": True})

    def oidc(self, request):
        self.oidc_calls.append(request)
        provider = next(p for p in self.config["providers"] if str(request.url) in (p["token_endpoint"], p["jwks_uri"]))
        key = self.realm_keys[provider["id"]]
        if request.url.path.endswith("/token"):
            body = parse_qs(request.content.decode())
            self.assertEqual(body["grant_type"], ["authorization_code"])
            self.assertEqual(body["redirect_uri"], ["https://sentinel.example/auth/callback/" + provider["id"]])
            import base64
            challenge = base64.urlsafe_b64encode(hashlib.sha256(body["code_verifier"][0].encode()).digest()).rstrip(b"=").decode()
            self.assertEqual(challenge, self.challenge)
            claims = {"iss": provider["issuer"], "aud": provider["client_id"], "sub": "subject-a", "exp": int(time.time()) + 60, "iat": int(time.time()), "nonce": self.nonce}
            if self.bad_claim: claims[self.bad_claim] = "wrong" if self.bad_claim != "exp" else 1
            signed = jwt.encode({"alg": "RS256", "kid": "test-key"}, claims, getattr(self, "signing_key_override", key))
            return httpx.Response(200, json={"access_token": "test-not-retained", "token_type": "Bearer", "id_token": signed})
        if request.url.path.endswith("/keys"): return httpx.Response(200, json={"keys": [key.as_dict(private=False)]})
        return httpx.Response(404)

    def login(self, bad_claim=None, provider="org-a"):
        self.bad_claim = bad_claim
        start = self.client.get("/auth/login/" + provider)
        self.assertEqual(start.status_code, 302)
        self.assertIn("HttpOnly", start.headers["set-cookie"]); self.assertIn("Secure", start.headers["set-cookie"])
        parameters = parse_qs(urlsplit(start.headers["location"]).query)
        self.assertEqual(parameters["code_challenge_method"], ["S256"])
        self.nonce = parameters["nonce"][0]; self.challenge = parameters["code_challenge"][0]
        response = self.client.get("/auth/callback/" + provider, params={"code": "test-code", "state": parameters["state"][0]})
        return response, parameters

    def add_second_realm(self):
        self.client.__exit__(None, None, None)
        value = policy()
        value["provider_issuers"]["org-b"] = ISSUER_B
        value["users"].append({**value["users"][0], "provider": "org-b", "namespaces": ["beta"], "teams": [], "admin": False})
        self.path.write_text(json.dumps(value))
        second = {key: val.replace("/realms/a", "/realms/b") if isinstance(val, str) else val
                  for key, val in self.config["providers"][0].items()}
        second["id"] = "org-b"
        self.config["providers"].append(second)
        # Distinct signing keys deliberately have the same kid on the same host.
        self.realm_keys["org-b"] = RSAKey.generate_key(2048, private=True, parameters={"kid": "test-key"})
        self.app = remote.create_app(self.config, backend_transport=httpx.MockTransport(self.backend), oidc_transport=httpx.MockTransport(self.oidc))
        self.client = TestClient(self.app, base_url=self.config["public_origin"], follow_redirects=False)
        self.client.__enter__()
        return value

    def bearer(self, secret=READER): return {"Authorization": "Bearer " + secret}

    def test_revoked_login_transaction_cannot_return_as_an_authenticated_session(self):
        gateway=self.app.state.gateway
        async def exchange(*args,**kwargs):
            gateway.sessions.records.clear()
            return {'userinfo':{'iss':self.config['providers'][0]['issuer'],'sub':'subject-a'}}
        client=gateway.oauth.create_client('org-a')
        with patch.object(client,'authorize_access_token',side_effect=exchange):
            self.assertEqual(self.login()[0].status_code,403)
        self.assertEqual(gateway.sessions.records,{})

    def test_oidc_signed_login_and_filtered_registry(self):
        response, _ = self.login(); self.assertEqual(response.status_code, 303)
        registry = self.client.get("/api/v1/namespaces").json()
        self.assertEqual([r["id"] for r in registry["namespaces"]], ["alpha"])
        self.assertNotIn("config_digest", json.dumps(registry))
        self.assertEqual(self.client.get("/view/alpha").status_code, 200)
        self.assertEqual(self.client.get("/view/beta").status_code, 403)
        data = self.app.state.gateway.sessions.records
        self.assertNotIn("test-not-retained", repr(data)); self.assertNotIn("id_token", repr(data))

    def test_task_projection_excludes_rig_history_and_raw_requires_daemon(self):
        original = self.app.state.gateway.backend
        async def tasks(path, **kwargs):
            if path.endswith("/tasks"): return task_snapshot()
            if path.endswith("/task-history"):
                snap = task_snapshot()
                return dict({key: snap[key] for key in ("project_id", "namespace", "scope_revision")},
                    schema_version="sentinel.task-evidence-history/1", next_after=2, has_more=False,
                    rows=[{key: snap[key] for key in ("revision", "received_ns", "admission", "payload")}])
            return await original(path, **kwargs)
        self.app.state.gateway.backend = tasks
        for resource, schema in (("tasks", "project-task-view"), ("task-history", "project-task-history")):
            response = self.client.get("/api/v4/namespaces/alpha/" + resource, headers=self.bearer())
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["schema_version"], "sentinel." + schema + "/1")
            self.assertNotIn(FOREIGN, response.text)
            self.assertIn("root-a", response.text)
            import jsonschema
            contract = json.loads((Path(__file__).resolve().parents[1] / "contracts" / (schema + ".schema.json")).read_text())
            jsonschema.validate(response.json(), contract)
            raw = self.client.get("/api/v4/namespaces/alpha/" + resource, headers=self.bearer(OWNER))
            self.assertIn(FOREIGN, raw.text)
        async def revoke_daemon(path, **kwargs):
            result = await tasks(path, **kwargs)
            value = json.loads(self.path.read_text()); value["revision"] += 1
            value["credentials"][2]["daemon_namespaces"] = []
            self.path.write_text(json.dumps(value))
            return result
        self.app.state.gateway.backend = revoke_daemon
        response = self.client.get("/api/v4/namespaces/alpha/tasks", headers=self.bearer(OWNER))
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(FOREIGN, response.text)

    def test_admin_revoked_while_reading_body_cannot_restore_self(self):
        response, _ = self.login(); self.assertEqual(response.status_code, 303)
        gate = self.app.state.gateway
        row = next(r for r in gate.sessions.records.values() if "identity" in r["data"])
        original = gate.body
        async def revoke_during_body(request):
            content = await original(request)
            changed = policy(); changed["revision"] = 2
            changed["users"].append(dict(changed["users"][0], subject="second-admin"))
            changed["users"][0]["admin"] = False
            self.path.write_text(json.dumps(changed))
            return content
        gate.body = revoke_during_body
        proposed = policy(); proposed["revision"] = 3
        response = self.client.post("/auth/admin", data={"csrf": row["data"]["csrf"], "revision": "2", "policy": json.dumps(proposed)},
                                    headers={"Origin": self.config["public_origin"]})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(json.loads(self.path.read_text())["users"][0]["admin"])

    def test_oidc_wrong_issuer_audience_nonce_expiry_and_subject(self):
        for claim in ("iss", "aud", "nonce", "exp", "sub"):
            with self.subTest(claim=claim):
                response, _ = self.login(claim); self.assertEqual(response.status_code, 403)
                self.assertEqual(self.client.get("/api/v1/namespaces").status_code, 401)

    def test_oidc_state_single_use_and_mixup(self):
        response, parameters = self.login(); self.assertEqual(response.status_code, 303)
        self.assertEqual(self.client.get("/auth/callback/org-a", params={"code": "again", "state": parameters["state"][0]}).status_code, 403)
        start = self.client.get("/auth/login/org-a")
        params = parse_qs(urlsplit(start.headers["location"]).query)
        self.assertEqual(self.client.get("/auth/callback/org-a", params={"code": "x", "state": params["state"][0], "iss": "https://evil.example"}).status_code, 403)

    def test_two_realms_same_subject_and_kid_keep_distinct_grants_and_key_caches(self):
        self.add_second_realm()
        for provider, namespace, issuer in (("org-a", "alpha", ISSUER_A), ("org-b", "beta", ISSUER_B), ("org-a", "alpha", ISSUER_A)):
            with self.subTest(provider=provider):
                self.assertEqual(self.login(provider=provider)[0].status_code, 303)
                result = self.client.get("/api/v1/namespaces")
                self.assertEqual([row["id"] for row in result.json()["namespaces"]], [namespace])
                identity = next(row["data"]["identity"] for row in self.app.state.gateway.sessions.records.values())
                self.assertEqual(identity["issuer"], issuer)
                self.assertEqual(identity["subject"], "subject-a")
        key_urls = {str(request.url) for request in self.oidc_calls if request.url.path.endswith("/keys")}
        self.assertEqual(key_urls, {ISSUER_A + "/keys", ISSUER_B + "/keys"})

    def test_alias_reassignment_denied_at_startup_and_policy_reload(self):
        replacement = copy.deepcopy(self.config)
        for key in ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri"):
            replacement["providers"][0][key] = replacement["providers"][0][key].replace("/realms/a", "/realms/b")
        with self.assertRaises(ValueError):
            remote.create_app(replacement, configure_oidc=False)
        self.assertEqual(self.login()[0].status_code, 303)
        update = policy(); update["revision"] = 2; update["provider_issuers"]["org-a"] = ISSUER_B
        self.path.write_text(json.dumps(update))
        before = len(self.backend_calls)
        result = self.client.get("/api/v1/namespaces")
        self.assertEqual(result.status_code, 503)
        self.assertEqual(len(self.backend_calls), before)
        self.assertNotIn("alpha-project", result.text)

    def test_other_realm_cached_key_cannot_validate_colliding_kid(self):
        self.add_second_realm()
        self.assertEqual(self.login()[0].status_code, 303)
        self.signing_key_override = self.realm_keys["org-a"]
        self.assertEqual(self.login(provider="org-b")[0].status_code, 403)
        before = len(self.backend_calls)
        self.assertEqual(self.client.get("/api/v1/namespaces").status_code, 401)
        self.assertEqual(len(self.backend_calls), before)

    def test_missing_or_mismatched_session_issuer_has_no_access(self):
        for issuer in (None, ISSUER_B):
            with self.subTest(issuer=issuer):
                self.assertEqual(self.login()[0].status_code, 303)
                identity = next(row["data"]["identity"] for row in self.app.state.gateway.sessions.records.values())
                if issuer is None: identity.pop("issuer")
                else: identity["issuer"] = issuer
                before = len(self.backend_calls)
                self.assertEqual(self.client.get("/api/v1/namespaces").status_code, 401)
                self.assertEqual(len(self.backend_calls), before)

    def test_login_transaction_issuer_mismatch_denied_before_cached_client_use(self):
        self.assertEqual(self.login()[0].status_code, 303)
        start = self.client.get("/auth/login/org-a")
        parameters = parse_qs(urlsplit(start.headers["location"]).query)
        gate = self.app.state.gateway
        gate.providers["org-a"]["issuer"] = ISSUER_B
        before = len(self.oidc_calls)
        result = self.client.get("/auth/callback/org-a", params={"code": "x", "state": parameters["state"][0]})
        self.assertEqual(result.status_code, 403)
        self.assertEqual(len(self.oidc_calls), before)

    def test_two_realm_login_callback_cannot_switch_provider(self):
        self.add_second_realm()
        start = self.client.get("/auth/login/org-a")
        parameters = parse_qs(urlsplit(start.headers["location"]).query)
        before = len(self.oidc_calls)
        result = self.client.get("/auth/callback/org-b", params={"code": "x", "state": parameters["state"][0]})
        self.assertEqual(result.status_code, 403)
        self.assertEqual(len(self.oidc_calls), before)

    def test_human_disable_session_revoke_or_issuer_change_during_backend_read(self):
        initial = self.add_second_realm()
        initial["users"][1]["admin"] = True  # Independent admitted recovery administrator.
        gate = self.app.state.gateway
        original = gate.backend
        for change in ("disabled", "session", "issuer"):
            with self.subTest(change=change):
                value = copy.deepcopy(initial); value["revision"] = gate.policy.revision + 1
                self.path.write_text(json.dumps(value))
                self.assertEqual(self.login()[0].status_code, 303)
                async def altered(path, **kwargs):
                    content = await original(path, **kwargs)
                    update = copy.deepcopy(value); update["revision"] += 1
                    if change == "disabled": update["users"][0]["enabled"] = False
                    elif change == "session": update["users"][0]["session_version"] += 1
                    else: update["provider_issuers"]["org-a"] = ISSUER_B
                    self.path.write_text(json.dumps(update))
                    return content
                gate.backend = altered
                result = self.client.get("/api/v1/namespaces")
                self.assertIn(result.status_code, (403, 503))
                self.assertNotIn("alpha-project", result.text)
                gate.backend = original

    def test_project_view_excludes_unbound_nodes_and_global_metadata(self):
        response = self.client.get("/api/v1/namespaces/alpha/project-view", headers=self.bearer())
        self.assertEqual(response.status_code, 200)
        value = response.json(); self.assertEqual(value["schema_version"], "sentinel.project-view/1")
        self.assertEqual(len(value["seats"]), 1)
        for secret in ("private-daemon-queue", '"cursor"', '"unbound"'): self.assertNotIn(secret, response.text)
        for resource in ("status", "snapshot", "history", "events"):
            self.assertEqual(self.client.get("/api/v1/namespaces/alpha/" + resource, headers=self.bearer()).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/namespaces/alpha/history", headers=self.bearer(OWNER)).status_code, 200)

    def test_producer_role_scope_and_instance(self):
        path = "/namespaces/alpha/v1/metrics"
        self.assertEqual(self.client.post(path, json=sample(), headers=self.bearer(PRODUCER)).status_code, 200)
        for secret in (READER, OWNER): self.assertEqual(self.client.post(path, json=sample(), headers=self.bearer(secret)).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/namespaces", headers=self.bearer(PRODUCER)).status_code, 403)
        self.assertEqual(self.client.post(path, json=sample("wrong"), headers=self.bearer(PRODUCER)).status_code, 403)
        self.assertEqual(self.client.post("/namespaces/beta/v1/metrics", json=sample(namespace="beta"), headers=self.bearer(PRODUCER)).status_code, 403)
        self.assertEqual(self.client.post(path, json=sample(), headers={**self.bearer(PRODUCER), "Origin": self.config["public_origin"]}).status_code, 403)

    def test_logout_csrf_and_policy_revocation(self):
        self.assertEqual(self.login()[0].status_code, 303)
        self.assertEqual(self.client.post("/auth/logout").status_code, 403)
        row = next(iter(self.app.state.gateway.sessions.records.values()))
        self.assertEqual(self.client.post("/auth/logout", data={"csrf": row["data"]["csrf"]}, headers={"Origin": self.config["public_origin"]}).status_code, 303)
        self.assertEqual(self.client.get("/api/v1/namespaces").status_code, 401)
        self.assertEqual(self.login()[0].status_code, 303)
        value = policy(); value["revision"] = 2; value["users"][0]["session_version"] = 2
        self.path.write_text(json.dumps(value))
        self.assertEqual(self.client.get("/api/v1/namespaces").status_code, 401)

    def test_admin_review_apply_and_revision_conflict(self):
        self.assertEqual(self.login()[0].status_code, 303)
        page = self.client.get("/auth/admin"); self.assertEqual(page.status_code, 200)
        self.assertIn("effective", page.text)
        row = next(iter(self.app.state.gateway.sessions.records.values()))
        value = policy(); value["revision"] = 2; value["teams"]["readers"]["namespaces"] = []
        form = {"csrf": row["data"]["csrf"], "revision": "1", "policy": json.dumps(value)}
        self.assertEqual(self.client.post("/auth/admin", data=form, headers={"Origin": self.config["public_origin"]}).status_code, 303)
        self.assertEqual(self.client.get("/api/v1/namespaces").json()["namespaces"], [])
        self.assertEqual(self.client.post("/auth/admin", data=form, headers={"Origin": self.config["public_origin"]}).status_code, 409)

    def test_transport_headers_unknown_routes_and_body_bound(self):
        path = "/api/v1/namespaces"
        self.assertEqual(self.client.get(path, headers={**self.bearer(), "X-Forwarded-Host": "anything"}).status_code, 403)
        self.assertEqual(self.client.get(path, headers={**self.bearer(), "Host": "evil.example"}).status_code, 403)
        self.assertEqual(self.client.get(path, headers={**self.bearer(), "Origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(self.client.get("http://sentinel.example/", headers=self.bearer()).status_code, 403)
        for forbidden in ("/terminal", "/api/v1/namespaces/alpha/%68istory", "/admin", "/proxy?url=http://evil"):
            self.assertIn(self.client.get(forbidden, headers=self.bearer()).status_code, (403, 404))
        oversized = b"x" * (self.config.get("limits", {}).get("body_bytes", 1048576) + 1)
        response = self.client.post("/namespaces/alpha/v1/metrics", content=oversized, headers={**self.bearer(PRODUCER), "Content-Type": "application/json"})
        self.assertIn(response.status_code, (400, 413, 503))

    def test_reader_revocation_on_next_request(self):
        self.assertEqual(self.client.get("/api/v1/namespaces", headers=self.bearer()).status_code, 200)
        value = policy(); value["revision"] = 2; value["credentials"][0]["revoked"] = True
        self.path.write_text(json.dumps(value))
        self.assertEqual(self.client.get("/api/v1/namespaces", headers=self.bearer()).status_code, 401)

    def test_login_transaction_state_substitution(self):
        start = self.client.get("/auth/login/org-a")
        parameters = parse_qs(urlsplit(start.headers["location"]).query)
        self.nonce = parameters["nonce"][0]; self.challenge = parameters["code_challenge"][0]
        before = len(self.oidc_calls)
        self.assertEqual(self.client.get("/auth/callback/org-a", params={"code": "x", "state": "wrong"}).status_code, 403)
        self.assertEqual(len(self.oidc_calls), before)

    def test_invalid_policy_fails_closed_without_stale_grants(self):
        self.path.write_text('{"invalid":true}')
        response = self.client.get("/api/v1/namespaces", headers=self.bearer())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.backend_calls, [])

    def test_expired_browser_session_and_bearer_cookie_confusion(self):
        self.assertEqual(self.login()[0].status_code, 303)
        self.assertEqual(self.client.get("/api/v1/namespaces", headers=self.bearer()).status_code, 401)
        row = next(iter(self.app.state.gateway.sessions.records.values()))
        row["expires"] = time.time() - 1
        self.assertEqual(self.client.get("/api/v1/namespaces").status_code, 401)

    def test_no_proxy_redirect_or_cross_namespace_request(self):
        self.assertEqual(self.client.get("/api/v1/namespaces/beta/roster", headers=self.bearer()).status_code, 403)
        self.assertEqual(self.backend_calls, [])
        self.assertEqual(self.client.get("/api/v1/namespaces/alpha/project-view?url=https://evil", headers=self.bearer()).status_code, 400)

    def test_revocation_during_backend_read_blocks_every_project_surface(self):
        gateway = self.app.state.gateway
        original = gateway.backend
        for route in ("/api/v1/namespaces", "/api/v1/namespaces/alpha/project-view", "/view/alpha", "/"):
            value = policy(); value["revision"] = gateway.policy.revision + 1
            self.path.write_text(json.dumps(value)); gateway.policy.load()
            revoked = False
            async def delayed(path, **kwargs):
                nonlocal revoked
                result = await original(path, **kwargs)
                await asyncio.sleep(0.01)
                if not revoked:
                    update = copy.deepcopy(value); update["revision"] += 1; update["credentials"][0]["revoked"] = True
                    self.path.write_text(json.dumps(update)); revoked = True
                return result
            gateway.backend = delayed
            with self.subTest(route=route):
                response = self.client.get(route, headers=self.bearer())
                self.assertEqual(response.status_code, 403)
                self.assertNotIn("node-a", response.text)
        gateway.backend = original

    def test_new_scope_resource_binding_and_audit_without_secret(self):
        envelope = sample(); envelope["resourceMetrics"][0]["scopeMetrics"][0]["scope"] = {"name": "new.reviewed.scope", "version": "1"}
        # Gateway checks the authenticated resource boundary; backend decides whether
        # a separately versioned scope is supported and has authoritative membership.
        self.assertEqual(self.client.post("/namespaces/alpha/v1/metrics", json=envelope, headers=self.bearer(PRODUCER)).status_code, 200)
        with self.assertLogs("sentinel.gateway.audit", level="INFO") as logs:
            self.client.get("/api/v1/namespaces/beta/roster", headers=self.bearer())
        self.assertIn("status=403", " ".join(logs.output))
        self.assertNotIn(READER, " ".join(logs.output))


class StreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_browser_boundary_cancels_total_request_and_releases_capacity(self):
        from types import SimpleNamespace
        stopped=asyncio.Event();messages=[]
        async def slow(scope,receive,send):
            try:await asyncio.Event().wait()
            finally:stopped.set()
        gateway=SimpleNamespace(config={'public_origin':'https://sentinel.example'},limits={'requests_per_minute':20,'concurrency':1,'request_seconds':.05,'send_seconds':1,'stream_seconds':1})
        boundary=remote.Boundary(slow,gateway)
        async def receive():return {'type':'http.request','body':b''}
        async def send(message):messages.append(message)
        await asyncio.wait_for(boundary({'type':'http','scheme':'https','method':'GET','headers':[(b'host',b'sentinel.example')],'path':'/','raw_path':b'/','query_string':b'','client':('fixture',1)},receive,send),2)
        self.assertTrue(stopped.is_set());self.assertEqual(boundary.active,0)
        self.assertEqual(messages[0]['status'],503)

    async def test_revocation_stops_idle_open_stream_and_closes_upstream(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"SENTINEL_TEST_OIDC_SECRET": "test-secret"}):
            path = Path(directory).resolve() / "policy.json"
            path.write_text(json.dumps(policy())); path.chmod(0o600)
            config = {"schema_version": remote.VERSION, "public_origin": "https://sentinel.example", "backend_url": "http://127.0.0.1:8765", "policy_file": str(path),
                      "providers": [{"id": "org-a", "issuer": "https://identity.example/realms/a", "client_id": "client", "client_secret_env": "SENTINEL_TEST_OIDC_SECRET",
                                     "authorization_endpoint": "https://identity.example/realms/a/auth", "token_endpoint": "https://identity.example/realms/a/token", "jwks_uri": "https://identity.example/realms/a/keys"}], "limits": {"stream_seconds": 3}}
            closed = []
            class Idle(httpx.AsyncByteStream):
                async def __aiter__(self):
                    yield b"event: change\ndata: {\"first\":true}\n\n"
                    await asyncio.sleep(30)
                    yield b"event: change\ndata: {\"leak\":true}\n\n"
                async def aclose(self): closed.append(True)
            app = remote.create_app(config, backend_transport=httpx.MockTransport(lambda request: httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=Idle())))
            messages = []
            async def send(message):
                messages.append(message)
                if message["type"] == "http.response.body" and b'"first"' in message.get("body", b""):
                    update = policy(); update["revision"] = 2; update["credentials"][2]["revoked"] = True
                    path.write_text(json.dumps(update))
            async def receive():
                await asyncio.sleep(30)
                return {"type": "http.disconnect"}
            scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"}, "http_version": "1.1", "method": "GET", "scheme": "https", "path": "/api/v2/namespaces/alpha/events", "raw_path": b"/api/v2/namespaces/alpha/events", "query_string": b"", "headers": [(b"host", b"sentinel.example"), (b"authorization", ("Bearer " + OWNER).encode())], "server": ("sentinel.example", 443), "client": ("127.0.0.1", 1), "root_path": ""}
            await asyncio.wait_for(app(scope, receive, send), 3)
            self.assertTrue(closed)
            self.assertNotIn(b'"leak"', b"".join(m.get("body", b"") for m in messages))
            self.assertEqual(app.state.gateway.active_streams, 0)
            await app.state.gateway.close()


if __name__ == "__main__": unittest.main(verbosity=2)
