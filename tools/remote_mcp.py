"""Optional read-only OAuth resource server using the official MCP 2 SDK.

The approved external issuer performs authorization and token issuance. This
server introspects tokens at a fixed RFC 7662 endpoint and admits only explicit
local subjects/grants. It never starts or changes the loopback receiver.
"""
from __future__ import annotations

import argparse
import asyncio
from contextvars import ContextVar
from contextlib import asynccontextmanager
import json
import logging
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode, urlsplit
from typing import Any

import httpx2 as httpx
from mcp import types
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse

try:
    from . import access_policy as access
    from .remote_gateway import Gateway, Boundary, BoundedTransport
except ImportError:
    import access_policy as access
    from remote_gateway import Gateway, Boundary, BoundedTransport

VERSION = "sentinel.remote-mcp-config/1"
SCOPE = "sentinel.read"
LOG = logging.getLogger("sentinel.mcp.audit")


def validate_config(value, gateway):
    try:
        expected = {"schema_version", "provider", "resource_url", "introspection_endpoint", "client_id", "client_secret_env"}
        if not isinstance(value, dict) or set(value) != expected or value["schema_version"] != VERSION:
            raise ValueError()
        if value["provider"] not in gateway.providers or value["resource_url"] != gateway.config["public_origin"] + "/mcp":
            raise ValueError()
        issuer = urlsplit(gateway.providers[value["provider"]]["issuer"])
        endpoint = urlsplit(value["introspection_endpoint"])
        if (endpoint.scheme != "https" or endpoint.netloc != issuer.netloc or endpoint.username or endpoint.password
                or endpoint.query or endpoint.fragment or not endpoint.path.startswith(issuer.path.rstrip("/") + "/")
                or "/../" in endpoint.path or "%" in endpoint.path):
            raise ValueError()
        access.text(value["client_id"], 256)
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,127}", value["client_secret_env"]): raise ValueError()
        return json.loads(access.canonical(value))
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ValueError("invalid remote MCP configuration") from None


class IntrospectionVerifier(TokenVerifier):
    """No cache: local grants and issuer revocation apply on each operation."""
    def __init__(self, gateway, config, transport=None, clock=time.time):
        self.gateway, self.config, self.clock = gateway, config, clock
        self.issuer = gateway.providers[config["provider"]]["issuer"]
        secret = os.environ.get(config["client_secret_env"])
        if not secret or len(secret) > 4096: raise ValueError("configured introspection secret reference unavailable")
        self.client = httpx.AsyncClient(auth=httpx.BasicAuth(config["client_id"], secret),
            timeout=httpx.Timeout(gateway.limits["request_seconds"], connect=3, pool=1),
            trust_env=False, follow_redirects=False,
            transport=BoundedTransport(transport or httpx.AsyncHTTPTransport(
                limits=httpx.Limits(max_connections=gateway.limits["concurrency"], max_keepalive_connections=8)), 64 * 1024))

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            if not isinstance(token, str) or not 20 <= len(token) <= 8192 or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
                return None
            response = await self.client.post(self.config["introspection_endpoint"],
                data={"token": token, "token_type_hint": "access_token"}, headers={"Accept": "application/json"})
            if response.status_code != 200: return None
            claims = json.loads(response.content, object_pairs_hook=access.strict_object)
            if not isinstance(claims, dict) or claims.get("active") is not True or claims.get("iss") != self.issuer:
                return None
            # Requiring one exact audience also rejects browser/client ID tokens.
            if claims.get("aud") not in (self.config["resource_url"], [self.config["resource_url"]]): return None
            if claims.get("token_type", "").lower() != "bearer" or type(claims.get("exp")) is not int or claims["exp"] <= self.clock():
                return None
            if "nbf" in claims and (type(claims["nbf"]) is not int or claims["nbf"] > self.clock()): return None
            if not isinstance(claims.get("scope"), str) or len(claims["scope"]) > 4096: return None
            scopes = claims["scope"].split()
            access.text(claims.get("sub"), 256); access.text(claims.get("client_id"), 256)
            principal = self.gateway.policy.load().human(self.config["provider"], claims["sub"], issuer=claims["iss"])
            if principal is None: return None
            return AccessToken(token=token, client_id=claims["client_id"], subject=claims["sub"],
                scopes=scopes, expires_at=claims["exp"], resource=self.config["resource_url"])
        except Exception:
            # Provider bodies and exception strings can contain credentials.
            LOG.info("token_denied action=introspection")
            return None


REQUEST_WORK=ContextVar('sentinel_mcp_request_work',default=None)

class MCPRequestLimits:
    """Bound SDK request lifetime and release; disallow ambient cookie auth."""
    def __init__(self, app, gateway):
        self.app, self.gateway = app, gateway

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        if (scope.get("query_string") or b"cookie" in headers or b"transfer-encoding" in headers
                or headers.get(b"content-encoding", b"identity") != b"identity"):
            return await JSONResponse({"error": "invalid request boundary"}, 403)(scope, receive, send)
        started = False; size = 0
        async def bounded_send(message):
            nonlocal started, size
            if message["type"] == "http.response.start": started = True
            if message["type"] == "http.response.body":
                size += len(message.get("body", b""))
                if size > self.gateway.limits["response_bytes"] * 3: raise ValueError("response too large")
            await send(message)
        work={'deadline':asyncio.get_running_loop().time()+self.gateway.limits['request_seconds'],'tasks':set()}
        context=REQUEST_WORK.set(work)
        try:
            await asyncio.wait_for(self.app(scope, receive, bounded_send), self.gateway.limits["request_seconds"])
        except (asyncio.TimeoutError, ValueError):
            LOG.info("request_denied action=bounded_request")
            pending=list(work['tasks'])
            for task in pending:task.cancel()
            if pending:
                try:await asyncio.wait_for(asyncio.gather(*pending,return_exceptions=True),1)
                except asyncio.TimeoutError:pass
            if not started:
                await JSONResponse({"error": "request unavailable"}, 503)(scope, receive, send)
        finally:
            REQUEST_WORK.reset(context)


class RemoteMCP:
    def __init__(self, gateway, verifier):
        self.gateway, self.verifier = gateway, verifier

    async def authorized(self, original, namespace=None):
        if original is None: raise ValueError("access denied")
        token = await self.verifier.verify_token(original.token)
        if token is None or token.subject != original.subject or SCOPE not in token.scopes:
            raise ValueError("access denied")
        policy = self.gateway.policy.load()
        principal = policy.human(self.verifier.config["provider"], token.subject, issuer=self.verifier.issuer)
        if principal is None or namespace is not None and not policy.permits(principal, namespace, "read"):
            raise ValueError("access denied")
        return principal

    async def read(self, domain, namespace=None, after=0, limit=100):
        work=REQUEST_WORK.get();task=asyncio.current_task()
        if work is not None:work['tasks'].add(task)
        try:
            deadline=work['deadline']-.02 if work is not None else asyncio.get_running_loop().time()+self.gateway.limits['request_seconds']
            async with asyncio.timeout_at(deadline):
                return await self._read(domain,namespace,after,limit)
        except asyncio.TimeoutError:
            LOG.info('tool_denied action=deadline')
            raise ToolError('read unavailable or access denied') from None
        finally:
            if work is not None:work['tasks'].discard(task)

    async def _read(self, domain, namespace=None, after=0, limit=100):
        try:
            token = get_access_token()
            if namespace is not None and (not isinstance(namespace, str) or not access.SLUG.fullmatch(namespace)):
                raise ValueError("invalid namespace")
            principal = await self.authorized(token, namespace)
            if domain == "namespaces":
                value = await self.gateway.registry(principal)
            elif domain == "project-view":
                value = await self.gateway.project_view(namespace)
            elif domain in {"tasks", "task-history"}:
                if type(after) is not int or not 0 <= after <= 9007199254740991 or type(limit) is not int or not 1 <= limit <= 100:
                    raise ValueError("invalid history bounds")
                query = "?" + urlencode({"after": after, "limit": limit}) if domain == "task-history" else ""
                value = await self.gateway.task_view(namespace, domain, query)
            elif domain == "recovery":
                value = await self.gateway.backend("/api/v4/namespaces/" + namespace + "/recovery")
            elif domain in {"evidence", "hooks"}:
                value = await self.gateway.backend("/api/v3/namespaces/" + namespace + "/" + domain)
            else:
                raise ValueError("unknown read domain")
            current = await self.authorized(token, namespace)
            if (current["key"] != principal["key"]
                    or namespace is None and current["namespaces"] != principal["namespaces"]):
                raise ValueError("access denied")
            return value
        except Exception:
            LOG.info("tool_denied action=read")
            raise ToolError("read unavailable or access denied") from None


def create_app(gateway_config, oauth_config, *, backend_transport=None, introspection_transport=None, clock=time.time):
    gateway = Gateway(gateway_config, backend_transport=backend_transport, clock=clock, configure_oidc=False)
    config = validate_config(oauth_config, gateway)
    verifier = IntrospectionVerifier(gateway, config, introspection_transport, clock)
    service = RemoteMCP(gateway, verifier)
    @asynccontextmanager
    async def lifespan(server):
        try: yield {}
        finally:
            await gateway.close()
            await verifier.client.aclose()
    server = MCPServer("Sentinel observations", instructions="Read only project-bound observations. Missing evidence is unknown, never proof of activity.",
        token_verifier=verifier, auth=AuthSettings(issuer_url=verifier.issuer, resource_server_url=config["resource_url"],
            required_scopes=[SCOPE], validate_token_resource=True), lifespan=lifespan, log_level="WARNING")
    annotations = types.ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    @server.tool(annotations=annotations, structured_output=True)
    async def sentinel_namespaces() -> dict[str, Any]:
        """List only namespaces granted to this external OAuth subject."""
        return await service.read("namespaces")
    @server.tool(annotations=annotations, structured_output=True)
    async def sentinel_project_view(namespace: str) -> dict[str, Any]:
        """Read declared seats and exact receiver-bound observations; daemon domains excluded."""
        return await service.read("project-view", namespace)
    @server.tool(annotations=annotations, structured_output=True)
    async def sentinel_evidence(namespace: str) -> dict[str, Any]:
        """Read independently configured project evidence with its own freshness."""
        return await service.read("evidence", namespace)
    @server.tool(annotations=annotations, structured_output=True)
    async def sentinel_hooks(namespace: str) -> dict[str, Any]:
        """Read explicit project-local hook evidence; no hook execution."""
        return await service.read("hooks", namespace)
    @server.tool(annotations=annotations, structured_output=True)
    async def sentinel_recovery(namespace: str) -> dict[str, Any]:
        """Read project-bound manager receipts; process health remains unknown."""
        return await service.read("recovery", namespace)
    @server.tool(annotations=annotations, structured_output=True)
    async def sentinel_tasks(namespace: str) -> dict[str, Any]:
        """Read admitted project roots, tasks and transitions; rig history excluded."""
        return await service.read("tasks", namespace)
    @server.tool(annotations=annotations, structured_output=True)
    async def sentinel_task_history(namespace: str, after: int = 0, limit: int = 100) -> dict[str, Any]:
        """Read bounded project task revisions; completeness and exclusions remain explicit."""
        return await service.read("task-history", namespace, after, limit)
    app = server.streamable_http_app(json_response=True, stateless_http=True,
        max_request_body_size=gateway.limits["body_bytes"],
        transport_security=TransportSecuritySettings(allowed_hosts=[urlsplit(gateway.config["public_origin"]).netloc],
            allowed_origins=[gateway.config["public_origin"]]))
    app.state.remote_mcp = service
    app.add_middleware(MCPRequestLimits, gateway=gateway)
    # The MCP middleware owns the whole-request deadline and SDK cancellation;
    # avoid two equal timers racing to cancel the same nested task group.
    app.add_middleware(Boundary, gateway=gateway, request_deadline=False)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway-config", required=True, type=Path)
    parser.add_argument("--oauth-config", required=True, type=Path)
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--tls-cert", required=True, type=Path)
    parser.add_argument("--tls-key", required=True, type=Path)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535: parser.error("invalid port")
    gateway_config = json.loads(access.private_read(args.gateway_config), object_pairs_hook=access.strict_object)
    oauth_config = json.loads(access.private_read(args.oauth_config), object_pairs_hook=access.strict_object)
    access.private_read(args.tls_key, 64 * 1024)
    if not args.tls_cert.is_file(): parser.error("certificate unavailable")
    app = create_app(gateway_config, oauth_config)
    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port, ssl_certfile=str(args.tls_cert), ssl_keyfile=str(args.tls_key),
        proxy_headers=False, workers=1, limit_concurrency=app.state.remote_mcp.gateway.limits["concurrency"],
        timeout_keep_alive=5, h11_max_incomplete_event_size=16384, access_log=False)


if __name__ == "__main__":
    main()
