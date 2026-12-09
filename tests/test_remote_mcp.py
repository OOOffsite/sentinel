"""Real MCP protocol with isolated external issuer and fixed-backend doubles."""
import copy
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import httpx2 as httpx
from starlette.testclient import TestClient
from tools import remote_gateway as gateway, remote_mcp as remote
from test_remote_gateway import policy, READER, PRODUCER, OWNER, FOREIGN, ISSUER_A, ISSUER_B, task_snapshot

TOKEN = "external-oauth-token-" + "a" * 43
class RemoteMCPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.path = Path(self.tmp.name).resolve() / "policy.json"
        self.path.write_text(json.dumps(policy())); self.path.chmod(0o600)
        self.gateway_config = {"schema_version": gateway.VERSION, "public_origin": "https://sentinel.example", "backend_url": "http://127.0.0.1:8765",
            "policy_file": str(self.path), "providers": [{"id": "org-a", "issuer": "https://identity.example/realms/a", "client_id": "unused-browser",
            "client_secret_env": "SENTINEL_UNUSED_BROWSER_SECRET", "authorization_endpoint": "https://identity.example/realms/a/authorize",
            "token_endpoint": "https://identity.example/realms/a/token", "jwks_uri": "https://identity.example/realms/a/keys"}]}
        self.config = {"schema_version": remote.VERSION, "provider": "org-a", "resource_url": "https://sentinel.example/mcp",
            "introspection_endpoint": "https://identity.example/realms/a/introspect", "client_id": "sentinel-resource",
            "client_secret_env": "SENTINEL_TEST_INTROSPECT_SECRET"}
        self.claims = {"active": True, "iss": "https://identity.example/realms/a", "aud": "https://sentinel.example/mcp", "scope": "sentinel.read",
            "sub": "subject-a", "client_id": "external-agent", "token_type": "Bearer", "exp": int(time.time()) + 60}
        self.backend_calls = []; self.introspection_calls = []; self.after_backend = None; self.introspection_response = None
        self.env = patch.dict(os.environ, {"SENTINEL_TEST_INTROSPECT_SECRET": "test-resource-secret"}); self.env.start()
        self.app = remote.create_app(self.gateway_config, self.config, backend_transport=httpx.MockTransport(self.backend),
            introspection_transport=httpx.MockTransport(self.introspect))
        self.client = TestClient(self.app, base_url="https://sentinel.example", follow_redirects=False)
        self.client.__enter__()
        self.extra_clients = []

    def tearDown(self):
        for client in self.extra_clients: client.__exit__(None, None, None)
        self.client.__exit__(None, None, None); self.env.stop(); self.tmp.cleanup()

    def add_second_realm(self):
        self.client.__exit__(None, None, None)
        value = policy(); value["provider_issuers"]["org-b"] = ISSUER_B
        value["users"].append({**value["users"][0], "provider": "org-b", "namespaces": ["beta"], "teams": [], "admin": True})
        self.path.write_text(json.dumps(value))
        second = {key: val.replace("/realms/a", "/realms/b") if isinstance(val, str) else val
                  for key, val in self.gateway_config["providers"][0].items()}
        second["id"] = "org-b"
        self.gateway_config["providers"].append(second)
        self.app = remote.create_app(self.gateway_config, self.config, backend_transport=httpx.MockTransport(self.backend),
            introspection_transport=httpx.MockTransport(self.introspect))
        self.client = TestClient(self.app, base_url="https://sentinel.example", follow_redirects=False)
        self.client.__enter__()
        config_b = {**self.config, "provider": "org-b", "introspection_endpoint": ISSUER_B + "/introspect"}
        self.claims_b = {**self.claims, "iss": ISSUER_B}
        def introspect_b(request):
            self.introspection_calls.append(request)
            self.assertEqual(str(request.url), config_b["introspection_endpoint"])
            data = parse_qs(request.content.decode())
            return httpx.Response(200, json=self.claims_b if data["token"] == [TOKEN] else {"active": False})
        app_b = remote.create_app(self.gateway_config, config_b, backend_transport=httpx.MockTransport(self.backend),
            introspection_transport=httpx.MockTransport(introspect_b))
        client_b = TestClient(app_b, base_url="https://sentinel.example", follow_redirects=False)
        client_b.__enter__(); self.extra_clients.append(client_b)
        return value, client_b

    def introspect(self, request):
        self.introspection_calls.append(request)
        self.assertEqual(str(request.url), self.config["introspection_endpoint"])
        self.assertTrue(request.headers["authorization"].startswith("Basic "))
        data = parse_qs(request.content.decode())
        self.assertEqual(data["token_type_hint"], ["access_token"])
        if self.introspection_response: return self.introspection_response()
        return httpx.Response(200, json=self.claims if data["token"] == [TOKEN] else {"active": False})

    def backend(self, request):
        self.backend_calls.append(request)
        self.assertEqual(request.url.host, "127.0.0.1")
        self.assertEqual(request.method, "GET")
        self.assertNotIn("authorization", request.headers); self.assertNotIn("cookie", request.headers)
        path = request.url.path
        if path == "/api/v1/namespaces":
            value = {"namespaces": [{"id": name, "project_id": name + "-project", "display_name": name, "private": FOREIGN} for name in ("alpha", "beta")]}
        elif path.endswith("/roster"):
            value = [{"seat": "team.lead", "team": "team", "runtime": "codex"}]
        elif path.endswith("/snapshot"):
            value = {"ttl_seconds": 60, "seats": [], "recent": [FOREIGN]}
        elif path.endswith("/tasks"):
            value = task_snapshot()
        elif path.endswith("/task-history"):
            source = task_snapshot()
            value = {key: source[key] for key in ("project_id", "namespace", "scope_revision")}
            value.update(schema_version="sentinel.task-evidence-history/1", rows=[{key: source[key] for key in ("revision", "received_ns", "admission", "payload")}], next_after=2, has_more=False)
        else:
            value = {"namespace": "alpha", "state": "waiting"}
        if self.after_backend: self.after_backend()
        return httpx.Response(200, json=value)

    def rpc(self, method="tools/list", params=None, token=TOKEN, client=None, **kwargs):
        headers = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}
        if token is not None: headers["Authorization"] = "Bearer " + token
        headers.update(kwargs.pop("headers", {}))
        return (client or self.client).post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, headers=headers, **kwargs)

    def call(self, name, arguments=None):
        return self.rpc("tools/call", {"name": name, "arguments": arguments or {}})

    def revoke_grant(self):
        value = json.loads(self.path.read_text()); value["revision"] += 1
        value["teams"]["readers"]["namespaces"] = []
        self.path.write_text(json.dumps(value))

    def test_metadata_challenge_initialize_and_read_only_tools(self):
        metadata = self.client.get("/.well-known/oauth-protected-resource/mcp")
        self.assertEqual(metadata.status_code, 200, metadata.text)
        self.assertEqual(metadata.json()["resource"], self.config["resource_url"])
        self.assertEqual(metadata.json()["authorization_servers"], [self.claims["iss"]])
        self.assertEqual(metadata.json()["scopes_supported"], ["sentinel.read"])
        response = self.rpc(token=None)
        self.assertEqual(response.status_code, 401)
        self.assertIn("resource_metadata=", response.headers["www-authenticate"])
        response = self.rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "fake-client", "version": "1"}})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("mcp-session-id", response.headers)
        response = self.rpc(); self.assertEqual(response.status_code, 200, response.text)
        tools = response.json()["result"]["tools"]
        self.assertEqual({t["name"] for t in tools}, {"sentinel_" + n for n in ("namespaces", "project_view", "evidence", "hooks", "tasks", "task_history", "recovery")})
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
        self.assertEqual(self.client.post("/register", json={}).status_code, 404)
        self.assertEqual(self.client.post("/token", json={}).status_code, 404)

    def test_namespace_scope_and_project_task_redaction(self):
        response = self.call("sentinel_namespaces")
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()["result"]
        self.assertFalse(result.get("isError"), response.text)
        self.assertEqual([row["id"] for row in result["structuredContent"]["namespaces"]], ["alpha"])
        for name in ("project_view", "evidence", "hooks", "tasks", "task_history", "recovery"):
            with self.subTest(name=name):
                response = self.call("sentinel_" + name, {"namespace": "alpha"})
                self.assertFalse(response.json()["result"].get("isError"), response.text)
                self.assertNotIn(FOREIGN, response.text)
        self.assertGreaterEqual(len(self.introspection_calls), 3 * 6)
        count = len(self.backend_calls)
        for namespace in ("beta", "../alpha", "alpha?url=http://evil"):
            response = self.call("sentinel_tasks", {"namespace": namespace})
            self.assertTrue(response.json()["result"]["isError"])
        self.assertEqual(len(self.backend_calls), count)

    def test_exact_issuer_audience_type_expiry_scope_and_subject(self):
        original = copy.deepcopy(self.claims)
        cases = [("active", False, 401), ("iss", original["iss"] + "/", 401), ("aud", "unused-browser", 401),
            ("aud", [original["aud"], "other"], 401), ("token_type", "ID", 401), ("exp", 1, 401), ("exp", True, 401),
            ("nbf", int(time.time()) + 1000, 401), ("scope", "unrelated", 403), ("sub", "unknown", 401)]
        for key, value, expected in cases:
            with self.subTest(key=key, value=value):
                self.claims = {**original, key: value}
                response = self.rpc()
                self.assertEqual(response.status_code, expected, response.text)
        for token in (READER, PRODUCER, OWNER): self.assertEqual(self.rpc(token=token).status_code, 401)
        self.assertEqual(self.backend_calls, [])

    def test_two_realms_same_subject_keep_separate_namespace_grants(self):
        _, client_b = self.add_second_realm()
        for client, namespace in ((self.client, "alpha"), (client_b, "beta"), (self.client, "alpha")):
            with self.subTest(namespace=namespace):
                result = self.rpc("tools/call", {"name": "sentinel_namespaces"}, client=client)
                self.assertEqual(result.status_code, 200, result.text)
                self.assertFalse(result.json()["result"].get("isError"), result.text)
                self.assertEqual([row["id"] for row in result.json()["result"]["structuredContent"]["namespaces"]], [namespace])
        self.claims_b["iss"] = ISSUER_A
        before = len(self.backend_calls)
        self.assertEqual(self.rpc(client=client_b).status_code, 401)
        self.assertEqual(len(self.backend_calls), before)

    def test_alias_reassignment_denied_at_startup_and_reload(self):
        replacement = copy.deepcopy(self.gateway_config)
        for key in ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri"):
            replacement["providers"][0][key] = replacement["providers"][0][key].replace("/realms/a", "/realms/b")
        config = {**self.config, "introspection_endpoint": ISSUER_B + "/introspect"}
        with self.assertRaises(ValueError): remote.create_app(replacement, config)
        self.assertEqual(self.rpc().status_code, 200)
        update = policy(); update["revision"] = 2; update["provider_issuers"]["org-a"] = ISSUER_B
        self.path.write_text(json.dumps(update))
        self.assertEqual(self.rpc().status_code, 401)
        self.assertEqual(self.backend_calls, [])

    def test_binding_change_during_read_releases_no_project_results(self):
        def change_binding():
            update = policy(); update["revision"] = 2; update["provider_issuers"]["org-a"] = ISSUER_B
            self.path.write_text(json.dumps(update))
        self.after_backend = change_binding
        result = self.call("sentinel_tasks", {"namespace": "alpha"})
        self.assertTrue(result.json()["result"]["isError"], result.text)
        self.assertNotIn("root-a", result.text)

    def test_disabled_same_subject_denied_before_and_after_backend(self):
        value, client_b = self.add_second_realm()
        def disable():
            update = copy.deepcopy(value); update["revision"] += 1; update["users"][0]["enabled"] = False
            self.path.write_text(json.dumps(update))
        self.after_backend = disable
        result = self.call("sentinel_tasks", {"namespace": "alpha"})
        self.assertTrue(result.json()["result"]["isError"], result.text)
        self.assertNotIn("root-a", result.text)
        self.after_backend = None
        before = len(self.backend_calls)
        self.assertEqual(self.rpc().status_code, 401)
        self.assertEqual(len(self.backend_calls), before)
        self.assertEqual(self.rpc(client=client_b).status_code, 200)

    def test_cached_verifier_issuer_mismatch_cannot_reuse_equal_subject_grants(self):
        self.assertEqual(self.rpc().status_code, 200)
        verifier = self.app.state.remote_mcp.verifier
        verifier.issuer = ISSUER_B
        self.claims["iss"] = ISSUER_B
        self.assertEqual(self.rpc().status_code, 401)
        self.assertEqual(self.backend_calls, [])

    def test_local_and_issuer_revocation_during_read(self):
        for revoke in (self.revoke_grant, lambda: self.claims.update(active=False)):
            self.after_backend = revoke
            response = self.call("sentinel_tasks", {"namespace": "alpha"})
            self.assertTrue(response.json()["result"]["isError"], response.text)
            self.assertNotIn("root-a", response.text)
            self.path.write_text(json.dumps({**policy(), "revision": self.app.state.remote_mcp.gateway.policy.revision + 1}))
            self.claims["active"] = True

    def test_registry_revocation_during_read(self):
        self.after_backend = self.revoke_grant
        response = self.call("sentinel_namespaces")
        self.assertTrue(response.json()["result"]["isError"])
        self.assertNotIn("alpha-project", response.text)

    def test_provider_failure_redirect_duplicate_claims_and_oversize(self):
        for response in (lambda: httpx.Response(302, headers={"Location": "https://evil.example"}),
                         lambda: httpx.Response(500, text=TOKEN),
                         lambda: httpx.Response(200, text='{"active": true, "active": false}'),
                         lambda: httpx.Response(200, content=b"x" * (65536 + 1))):
            self.introspection_response = response
            result = self.rpc()
            self.assertEqual(result.status_code, 401)
            self.assertNotIn(TOKEN, result.text)
        self.assertEqual(len(self.introspection_calls), 4)

    def test_transport_and_body_bounds_and_safe_audit(self):
        for headers in ({"Cookie": "ambient=1"}, {"Origin": "https://evil.example"}, {"X-Forwarded-Proto": "https"}, {"Content-Encoding": "gzip"}):
            with self.assertLogs("sentinel.gateway.audit", level="INFO") as logs:
                response = self.rpc(headers=headers)
            self.assertEqual(response.status_code, 403)
            self.assertNotIn(TOKEN, " ".join(logs.output))
        response = self.client.post("/mcp", content=b"x" * (1048576 + 1), headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
        self.assertEqual(response.status_code, 413, response.text)
        self.assertEqual(self.backend_calls, [])

    def test_task_history_bounds_and_unknown_tool(self):
        for arguments in ({"namespace": "alpha", "after": -1}, {"namespace": "alpha", "limit": 101}):
            result = self.call("sentinel_task_history", arguments)
            self.assertTrue(result.json()["result"]["isError"])
        result = self.call("openrig_terminal", {})
        self.assertTrue(result.json()["result"]["isError"])
        self.assertEqual(self.backend_calls, [])

    def test_request_deadline_cancels_delayed_backend(self):
        gate = self.app.state.remote_mcp.gateway
        gate.limits["request_seconds"] = 1
        cancelled = []
        async def delayed(path):
            try: await asyncio.sleep(10)
            finally: cancelled.append(True)
        gate.backend = delayed
        start = time.monotonic()
        response = self.call("sentinel_tasks", {"namespace": "alpha"})
        self.assertIn(response.status_code, (200,503), response.text)
        if response.status_code==200:self.assertTrue(response.json()['result']['isError'])
        self.assertLess(time.monotonic() - start, 3)
        self.assertTrue(cancelled)

    def test_config_rejects_unapproved_introspection_or_resource(self):
        for key, value in (("resource_url", "https://other.example/mcp"), ("provider", "org-b"),
                           ("introspection_endpoint", "https://evil.example/token"),
                           ("introspection_endpoint", "https://identity.example/other/token"),
                           ("introspection_endpoint", "https://identity.example/realms/a/../token")):
            with self.subTest(key=key, value=value):
                with self.assertRaises(ValueError):
                    remote.validate_config({**self.config, key: value}, self.app.state.remote_mcp.gateway)


if __name__ == "__main__": unittest.main()
