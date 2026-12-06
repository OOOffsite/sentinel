"""Explicit offline archive operations; importing this module starts nothing."""
from contextlib import ExitStack
import argparse
import importlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys

try:
    from . import sentinel, tiered_archive as archive
except ImportError:
    import sentinel
    import tiered_archive as archive


MAX_CONFIG_BYTES = 512 * 1024


def _module(name):
    return importlib.import_module("." + name, __package__) if __package__ else importlib.import_module(name)


def _pairs(items):
    value = {}
    for key, item in items:
        if key in value:
            raise ValueError("duplicate configuration key")
        value[key] = item
    return value


def _constant(_):
    raise ValueError("invalid JSON constant")


def _read_config(path):
    """Bounded regular-file reads; do not follow links or block on a FIFO."""
    if ".." in path.parts:
        raise ValueError("ambiguous configuration path")
    path = Path(os.path.abspath(path))
    if not all(getattr(os, key, 0) for key in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK")):
        raise OSError("secure configuration reads unavailable")
    with ExitStack() as stack:
        parent = None
        for part in (path.anchor, *path.parts[1:-1]):
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            stack.callback(os.close, parent)
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        stack.callback(os.close, fd)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_CONFIG_BYTES:
            raise ValueError("configuration size or type")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(MAX_CONFIG_BYTES + 1)
        after = os.fstat(fd)
        if len(raw) > MAX_CONFIG_BYTES or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("configuration changed")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
    if not isinstance(value, dict):
        raise ValueError("configuration must be an object")
    json.dumps(value, allow_nan=False)  # Also reject numeric overflow such as 1e999.
    return value


def _selection(args):
    config = sentinel.validate_config(_read_config(args.config))
    options = {}
    for option, module_name in (("evidence_config", "evidence_sources"), ("task_config", "task_evidence"),
                                ("recovery_config", "recovery_evidence"), ("fleet_config", "fleet_evidence")):
        path = getattr(args, option)
        if path is None:
            continue
        value = _module(module_name).validate_config(_read_config(path), config["project_id"])
        if option in ("task_config", "fleet_config") and value["namespace"] != config["namespace"]:
            raise ValueError("configuration namespace mismatch")
        options[option] = value
    if args.metric_details:
        options["metric_details"] = True
    if args.recovery_config is not None:
        options["recovery_interval"] = args.recovery_interval if args.recovery_interval is not None else 30
    return config, options


def _integer(low, high):
    def parse(text):
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError("an integer is required") from None
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
        return value
    return parse


def parser():
    result = argparse.ArgumentParser(prog="sentinel-archive", description=(
        "Explicit offline archive maintenance. Stop the selected receiver, exporter and archive "
        "coordinator under their existing custody before use. No process is stopped or started here."))
    commands = result.add_subparsers(dest="command", required=True)
    for name, help_text in (("migrate", "Copy a journal into a new verified archive directory; retain the source"),
                            ("status", "Report archive catalog and pending hot rows"),
                            ("archive-once", "Archive one bounded batch of eligible observation rows"),
                            ("history", "Read one bounded page across hot and cold history")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--config", type=Path, required=True, help="Exact active receiver configuration")
        command.add_argument("--offline", action="store_true", required=True,
                             help="Acknowledge that the selected source/store and writers are stopped under reviewed custody")
        command.add_argument("--evidence-config", type=Path, help="Same independent evidence selection as the receiver")
        command.add_argument("--task-config", type=Path, help="Same project-bound task selection as the receiver")
        command.add_argument("--recovery-config", type=Path, help="Same project-bound recovery selection as the receiver")
        command.add_argument("--recovery-interval", type=_integer(5, 600), help="Preserve the recovery interval; default 30 with recovery config")
        command.add_argument("--fleet-config", type=Path, help="Same rig-bound fleet selection as the receiver")
        command.add_argument("--metric-details", action="store_true", help="Preserve the receiver's metric detail selection")
        if name == "migrate":
            command.add_argument("--source", type=Path, required=True, help="Existing source SQLite journal; retained unchanged")
            command.add_argument("--destination", type=Path, required=True, help="New, nonexistent archive store directory")
        else:
            command.add_argument("--directory", type=Path, required=True, help="Explicit migrated archive store directory")
        if name == "history":
            command.add_argument("--after", type=_integer(0, archive.MAX_INTEGER), default=0)
            command.add_argument("--through", type=_integer(0, archive.MAX_INTEGER), help="Pin a prior page's high_watermark")
            command.add_argument("--limit", type=_integer(1, 500), default=100)
            command.add_argument("--kind", choices=("metric", "log"))
            command.add_argument("--node", help="Exact node token; no SQL or expression evaluation")
    return result


def _error(reason, code):
    print(json.dumps({"error": reason}, separators=(",", ":")), file=sys.stderr)
    return code


def main(argv=None):
    arguments = parser()
    args = arguments.parse_args(argv)
    if args.recovery_interval is not None and args.recovery_config is None:
        arguments.error("--recovery-interval requires --recovery-config")
    try:
        config, options = _selection(args)
        query = None
        if args.command == "history":
            query = archive.HistoryQuery(config["project_id"], config["namespace"], after=args.after,
                                         through=args.through, limit=args.limit, kind=args.kind, node=args.node)
            query.validate(config)
    except ImportError:
        return _error("configuration_support_unavailable", 3)
    except (ValueError, TypeError, OSError, KeyError, RecursionError, OverflowError):
        return _error("invalid_configuration_or_query", 2)
    try:
        if args.command == "migrate":
            store = archive.migrate(args.source, args.destination, config, offline=True, **options)
            value = store.archive_status()
        else:
            store = archive.ArchiveStore(args.directory, config, **options)
            if args.command == "history":
                value = store.query_history(query)
            elif args.command == "archive-once":
                value = store.archive_once()
            else:
                value = store.archive_status()
    except ValueError:
        return _error("archive_request_invalid", 2)
    except (OSError, sqlite3.Error, ImportError, RuntimeError):
        return _error("archive_unavailable", 3)
    print(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False))
    # Preserve status evidence even when the maintenance clock cannot advance.
    return 4 if args.command in ("migrate", "archive-once") and value.get("clock_regressed") is True else 0


if __name__ == "__main__":
    raise SystemExit(main())
