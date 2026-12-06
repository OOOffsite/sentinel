"""Dependency-light entry points for the optional authenticated listeners.

Help and argument shape remain available with the core installation. The service
modules retain configuration, credential, TLS and launch validation authority.
"""
import argparse
import importlib
from pathlib import Path


def _parser(remote_mcp):
    command = "sentinel-remote-mcp" if remote_mcp else "sentinel-gateway"
    description = ("Read-only Sentinel OAuth MCP resource server. Uses an approved external issuer; "
                   "does not start or change the loopback receiver." if remote_mcp else
                   "Authenticated HTTPS gateway for Sentinel's loopback receiver. Does not start "
                   "a backend or proxy OpenRig controls. Run one worker; restart revokes sessions.")
    parser = argparse.ArgumentParser(prog=command, description=description)
    for flag in (("--gateway-config", "--oauth-config") if remote_mcp else ("--config",)):
        parser.add_argument(flag, required=True, type=Path)
    parser.add_argument("--host", required=True, help="Exact authorized bind address")
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--tls-cert", required=True, type=Path)
    parser.add_argument("--tls-key", required=True, type=Path)
    return parser


def _main(remote_mcp):
    parser = _parser(remote_mcp)
    parser.parse_args()  # Help exits before any optional import or file read.
    module_name = "remote_mcp" if remote_mcp else "remote_gateway"
    extras = "remote,mcp" if remote_mcp else "remote"
    try:
        # The gateway imports uvicorn only after configuration validation. Check
        # it here so a partial extra fails before reading credentials or files.
        importlib.import_module("uvicorn")
        module = (importlib.import_module("." + module_name, __package__) if __package__
                  else importlib.import_module(module_name))
    except ImportError:
        parser.exit(2, f"Optional dependencies are missing or incompatible; install 'sentinel-openrig[{extras}]'.\n")
    # Preserve the original argument vector; the existing parser owns execution.
    return module.main()


def gateway_main():
    return _main(False)


def remote_mcp_main():
    return _main(True)
