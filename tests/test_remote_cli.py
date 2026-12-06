"""Core-only help and dependency failure must never start a remote listener."""
import argparse
import ast
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import remote_cli


class RemoteCLI(unittest.TestCase):
    def argv(self, remote_mcp):
        config = ["--gateway-config", "/unread/gateway.json", "--oauth-config", "/unread/oauth.json"] if remote_mcp else ["--config", "/unread/gateway.json"]
        return ["sentinel-remote-mcp" if remote_mcp else "sentinel-gateway", *config,
                "--host", "127.0.0.1", "--port", "9443", "--tls-cert", "/unread/cert.pem", "--tls-key", "/unread/key.pem"]

    def command(self, remote_mcp):
        return remote_cli.remote_mcp_main if remote_mcp else remote_cli.gateway_main

    def isolated(self, remote_mcp, args):
        entry = "remote_mcp_main" if remote_mcp else "gateway_main"
        program = ("import sys; sys.path.insert(0,sys.argv.pop(1)); "
                   "from tools import remote_cli; "
                   "assert not any(n in sys.modules for n in ('authlib','mcp','httpx2','starlette','uvicorn')); "
                   f"raise SystemExit(remote_cli.{entry}())")
        return subprocess.run([sys.executable, "-I", "-S", "-B", "-c", program, str(ROOT), *args],
                              cwd=ROOT, text=True, capture_output=True, timeout=10)

    def test_core_only_help_needs_no_optional_imports(self):
        for remote_mcp in (False, True):
            with self.subTest(remote_mcp=remote_mcp):
                result = self.isolated(remote_mcp, ["--help"])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                for flag in self.argv(remote_mcp)[1::2]:
                    self.assertIn(flag, result.stdout)
                self.assertIn("usage:", result.stdout)

    def test_core_only_invocation_has_actionable_extra_error(self):
        for remote_mcp in (False, True):
            with self.subTest(remote_mcp=remote_mcp):
                result = self.isolated(remote_mcp, self.argv(remote_mcp)[1:])
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("sentinel-openrig[remote,mcp]" if remote_mcp else "sentinel-openrig[remote]", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotIn("/unread", result.stderr)

    def test_delegates_unchanged_argv_to_existing_main(self):
        for remote_mcp in (False, True):
            with self.subTest(remote_mcp=remote_mcp):
                argv = self.argv(remote_mcp)
                seen = []
                def main():
                    self.assertIs(sys.argv, argv)
                    seen.append(list(sys.argv))
                    return 17
                def importer(name, package=None):
                    if name == "uvicorn":
                        return SimpleNamespace()
                    self.assertEqual(name, ".remote_mcp" if remote_mcp else ".remote_gateway")
                    self.assertEqual(package, "tools")
                    return SimpleNamespace(main=main)
                with patch.object(sys, "argv", argv), patch.object(remote_cli.importlib, "import_module", side_effect=importer):
                    self.assertEqual(self.command(remote_mcp)(), 17)
                self.assertEqual(seen, [argv])

    def test_dependency_failure_omits_exception_and_does_not_delegate(self):
        for remote_mcp in (False, True):
            with self.subTest(remote_mcp=remote_mcp):
                errors = io.StringIO()
                with patch.object(sys, "argv", self.argv(remote_mcp)), redirect_stderr(errors):
                    with patch.object(remote_cli.importlib, "import_module", side_effect=ImportError("PRIVATE_DEPENDENCY_PATH")):
                        with self.assertRaises(SystemExit) as result:
                            self.command(remote_mcp)()
                self.assertEqual(result.exception.code, 2)
                self.assertNotIn("PRIVATE_DEPENDENCY_PATH", errors.getvalue())

    def test_help_and_invalid_arguments_do_not_load_frameworks(self):
        for remote_mcp in (False, True):
            for args, status in ((["--help"], 0), ([], 2), (["--unknown"], 2)):
                with self.subTest(remote_mcp=remote_mcp, args=args):
                    with patch.object(sys, "argv", ["sentinel", *args]), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                        with patch.object(remote_cli.importlib, "import_module") as importer:
                            with self.assertRaises(SystemExit) as result:
                                self.command(remote_mcp)()
                    self.assertEqual(result.exception.code, status)
                    importer.assert_not_called()

    def test_execution_errors_remain_owned_by_service(self):
        def main():
            raise ValueError("configuration rejected")
        with patch.object(sys, "argv", self.argv(False)), patch.object(remote_cli.importlib, "import_module", return_value=SimpleNamespace(main=main)):
            with self.assertRaisesRegex(ValueError, "configuration rejected"):
                remote_cli.gateway_main()

    def test_wrapper_argument_shape_matches_existing_service_parsers(self):
        # A new service flag must also be discoverable without optional packages.
        for remote_mcp in (False, True):
            with self.subTest(remote_mcp=remote_mcp):
                name = "remote_mcp.py" if remote_mcp else "remote_gateway.py"
                tree = ast.parse((ROOT / "tools" / name).read_text())
                main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
                expected = {}
                for node in ast.walk(main):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
                        values = {keyword.arg: keyword.value for keyword in node.keywords}
                        expected[node.args[0].value] = (ast.literal_eval(values["required"]), values["type"].id if "type" in values else None)
                actual = {action.option_strings[0]: (action.required, action.type.__name__ if action.type else None)
                          for action in remote_cli._parser(remote_mcp)._actions if not isinstance(action, argparse._HelpAction)}
                self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
