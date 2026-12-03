"""Bounded, metadata-only Claude Code hook journal; no OpenRig identity claims.

This file is copied into a project's .sentinel directory and can run standalone.
Capture is fail-open: a malformed input, busy journal, or filesystem failure never
blocks the harness. The reader is fail-closed and never creates files or prunes.
An event means this hook was invoked, not that an agent is alive or work accepted.
SQLite images are atomically published under a POSIX advisory lock. SQLite never
opens a project file itself, so it cannot follow a swapped path or write sidecars.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import select
import sqlite3
import stat
import sys
import time

MAX_INPUT_BYTES = 256 * 1024
MAX_CONFIG_BYTES = 64 * 1024
MAX_DB_BYTES = 2 * 1024 * 1024
MAX_EVENTS = 2000
MAX_LIMIT = 250
MAX_SEQUENCE = 9007199254740991
RETENTION_SECONDS = 7 * 24 * 60 * 60
TTL_SECONDS = 90
READ_SECONDS = 1.0
EVENTS = {"SessionStart", "PostToolUse", "PostToolUseFailure", "Stop", "SessionEnd"}
CATEGORIES = {"none", "file_read", "file_write", "shell", "search", "network", "other"}
PROJECT = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
TOKEN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
HEX = re.compile(r"^[a-f0-9]{64}$")
CLAIMS = {"agent_liveness": "unverified", "task_completion": "unverified",
          "openrig_identity": "unverified", "history_completeness": "unknown"}
TABLES = {
    "identity": "CREATE TABLE identity (id INTEGER PRIMARY KEY CHECK (id=1), binding TEXT NOT NULL)",
    "events": "CREATE TABLE events (seq INTEGER PRIMARY KEY AUTOINCREMENT, captured_ns TEXT NOT NULL, event TEXT NOT NULL, session_ref TEXT NOT NULL, tool_category TEXT NOT NULL)",
}


class HookError(ValueError):
    """A fixed reason safe for public diagnostics, never a source value or path."""


def _require(condition, reason="invalid_source"):
    if not condition:
        raise HookError(reason)


def _object(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result)
        result[key] = value
    return result


def _json(raw):
    return json.loads(raw, object_pairs_hook=_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(HookError("invalid_source")))


def _clock(value):
    _require(type(value) is int and 0 <= value <= 18446744073709551615)
    return value


@contextmanager
def _directory(directory):
    path = Path(directory).absolute()
    _require(path.anchor == "/" and ".." not in path.parts, "unsafe_source")
    _require(os.open in os.supports_dir_fd and bool(getattr(os, "O_NOFOLLOW", 0)), "unsafe_source")
    descriptors = []
    try:
        parent = None
        for part in ("/", *path.parts[1:]):
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK,
                             dir_fd=parent)
            descriptors.append(parent)
        info = os.fstat(parent)
        _require(info.st_uid == os.getuid() and not (info.st_mode & 0o022), "unsafe_source")
        yield parent
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def _regular(info, maximum):
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
             info.st_uid == os.getuid() and not (info.st_mode & 0o022) and
             info.st_size <= maximum, "unsafe_source")


def _read(fd, name, maximum):
    descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    try:
        before = os.fstat(descriptor)
        _regular(before, maximum)
        chunks, count = [], 0
        while count <= maximum:
            chunk = os.read(descriptor, min(65536, maximum + 1 - count))
            if not chunk:
                break
            chunks.append(chunk)
            count += len(chunk)
        after = os.fstat(descriptor)
        _require(count <= maximum and
                 (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                 (after.st_size, after.st_mtime_ns, after.st_ctime_ns), "unsafe_source")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _config(fd):
    value = _json(_read(fd, "setup.json", MAX_CONFIG_BYTES))
    _require(isinstance(value, dict) and value.get("schema_version") == "1.0.0")
    _require(isinstance(value.get("project_id"), str) and PROJECT.fullmatch(value["project_id"]))
    _require(isinstance(value.get("namespace"), str) and TOKEN.fullmatch(value["namespace"]))
    _require(value.get("harness") in {"claude-code", "none"})
    _require(isinstance(value.get("hook_token"), str) and
             re.fullmatch(r"[a-f0-9]{32}", value["hook_token"]))
    return {key: value[key] for key in ("project_id", "namespace", "harness", "hook_token")}


def _binding(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _sidecars(fd):
    for suffix in ("-journal", "-wal", "-shm"):
        try:
            os.stat("hooks.sqlite3" + suffix, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            continue
        raise HookError("unsafe_source")


@contextmanager
def _database(raw, binding, create=False):
    connection = sqlite3.connect(":memory:")
    deadline = time.monotonic() + 0.25
    try:
        _require(hasattr(connection, "serialize") and hasattr(connection, "deserialize"))
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_DB_BYTES)
        connection.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        connection.execute("PRAGMA trusted_schema=OFF")
        if create:
            for sql in TABLES.values():
                connection.execute(sql)
            connection.execute("INSERT INTO identity VALUES(1, ?)", (binding,))
        else:
            _require(raw and len(raw) <= MAX_DB_BYTES)
            connection.deserialize(raw)
            definitions = connection.execute("SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
            _require(dict(definitions) == TABLES)
            _require(connection.execute("SELECT id,binding FROM identity").fetchall() == [(1, binding)], "binding_changed")
            _require(connection.execute("PRAGMA quick_check(1)").fetchone() == ("ok",))
        connection.execute("PRAGMA max_page_count=512")
        _require(connection.execute("PRAGMA page_count").fetchone()[0] <= 512)
        yield connection
    finally:
        connection.close()


def _events(connection):
    rows = connection.execute("SELECT seq,captured_ns,event,session_ref,tool_category FROM events ORDER BY seq DESC LIMIT ?",
                              (MAX_EVENTS + 1,)).fetchall()
    _require(len(rows) <= MAX_EVENTS)
    prior_sequence = MAX_SEQUENCE + 1
    prior_capture = 18446744073709551615
    for sequence, captured, event, session, category in rows:
        _require(type(sequence) is int and 0 < sequence < prior_sequence)
        _require(isinstance(captured, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", captured))
        _clock(int(captured))
        _require(int(captured) <= prior_capture)
        _require(event in EVENTS and isinstance(session, str) and HEX.fullmatch(session) and category in CATEGORIES)
        _require(category == "none" if event not in {"PostToolUse", "PostToolUseFailure"} else category != "none")
        prior_sequence = sequence
        prior_capture = int(captured)
    return rows


def _metadata(payload, config):
    _require(isinstance(payload, dict) and payload.get("hook_event_name") in EVENTS)
    session = payload.get("session_id")
    _require(isinstance(session, str) and 1 <= len(session) <= 512)
    event = payload["hook_event_name"]
    category = "none"
    if event in {"PostToolUse", "PostToolUseFailure"}:
        name = payload.get("tool_name")
        _require(isinstance(name, str) and 1 <= len(name) <= 512)
        category = {"Read": "file_read", "Write": "file_write", "Edit": "file_write",
                    "MultiEdit": "file_write", "NotebookEdit": "file_write", "Bash": "shell",
                    "Grep": "search", "Glob": "search", "WebFetch": "network",
                    "WebSearch": "network"}.get(name, "other")
    session_ref = hmac.new(bytes.fromhex(config["hook_token"]), session.encode(), hashlib.sha256).hexdigest()
    return event, session_ref, category


@contextmanager
def _lock(fd):
    import fcntl
    descriptor = os.open(".hooks.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=fd)
    locked = False
    try:
        _regular(os.fstat(descriptor), 0)
        deadline = time.monotonic() + 0.25
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise HookError("source_busy") from None
                time.sleep(0.01)
        yield
    finally:
        if locked:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def capture(directory, payload, now_ns=None):
    """Capture one allowlisted event; callers other than main receive fixed errors."""
    now = _clock(time.time_ns() if now_ns is None else now_ns)
    with _directory(directory) as fd:
        config = _config(fd)
        _require(config["harness"] == "claude-code", "hooks_disabled")
        event, session_ref, category = _metadata(payload, config)
        with _lock(fd):
            _sidecars(fd)
            try:
                raw = _read(fd, "hooks.sqlite3", MAX_DB_BYTES)
            except FileNotFoundError:
                raw = None
            with _database(raw, _binding(config), create=raw is None) as db:
                rows = _events(db)
                _require(not rows or now >= int(rows[0][1]), "clock_regression")
                sequence_rows = db.execute("SELECT seq FROM sqlite_sequence WHERE name='events'").fetchall()
                _require(len(sequence_rows) <= 1)
                high = sequence_rows[0][0] if sequence_rows else 0
                _require(type(high) is int and 0 <= high < MAX_SEQUENCE)
                db.execute("DELETE FROM events WHERE CAST(captured_ns AS INTEGER) < ?", (max(0, now - RETENTION_SECONDS * 10**9),))
                db.execute("INSERT INTO events(captured_ns,event,session_ref,tool_category) VALUES(?,?,?,?)",
                           (str(now), event, session_ref, category))
                db.execute("DELETE FROM events WHERE seq NOT IN (SELECT seq FROM events ORDER BY seq DESC LIMIT ?)", (MAX_EVENTS,))
                db.commit()
                data = db.serialize()
                _require(len(data) <= MAX_DB_BYTES)
            _require(_config(fd) == config, "binding_changed")
            _sidecars(fd)
            try:
                current = _read(fd, "hooks.sqlite3", MAX_DB_BYTES)
            except FileNotFoundError:
                current = None
            _require(current == raw, "invalid_source")
            temporary = ".hooks-" + secrets.token_hex(12)
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, "hooks.sqlite3", src_dir_fd=fd, dst_dir_fd=fd)
                os.fsync(fd)
            finally:
                try:
                    os.unlink(temporary, dir_fd=fd)
                except FileNotFoundError:
                    pass


def snapshot(directory, project_id, namespace, limit=100, now_ns=None):
    """Return bounded receipt metadata. Never creates, prunes, or refreshes evidence."""
    _require(isinstance(project_id, str) and PROJECT.fullmatch(project_id), "invalid_request")
    _require(isinstance(namespace, str) and TOKEN.fullmatch(namespace), "invalid_request")
    _require(type(limit) is int and 1 <= limit <= MAX_LIMIT, "invalid_request")
    now = _clock(time.time_ns() if now_ns is None else now_ns)
    value = {"schema": "sentinel.hook-evidence/1", "source": "claude-code.project-hooks",
             "project_id": project_id, "namespace": namespace, "read_ns": str(now),
             "state": "absent", "reason": "not_initialized", "ttl_seconds": TTL_SECONDS,
             "retention_seconds": RETENTION_SECONDS, "capacity": MAX_EVENTS,
             "retained_count": 0, "last_sequence": None, "last_captured_ns": None,
             "events": [], "claims": dict(CLAIMS)}
    try:
        with _directory(directory) as fd:
            config = _config(fd)
            _require((config["project_id"], config["namespace"]) == (project_id, namespace), "binding_changed")
            if config["harness"] != "claude-code":
                value["reason"] = "hooks_disabled"
                return value
            _sidecars(fd)
            try:
                raw = _read(fd, "hooks.sqlite3", MAX_DB_BYTES)
            except FileNotFoundError:
                value["reason"] = "no_events"
                return value
            with _database(raw, _binding(config)) as db:
                db.execute("PRAGMA query_only=ON")
                rows = _events(db)
            _require(_config(fd) == config, "binding_changed")
        if not rows:
            value["reason"] = "no_events"
            return value
        age = now - int(rows[0][1])
        value.update(state="unknown" if age < 0 else "stale" if age > TTL_SECONDS * 10**9 else "current",
                     reason="future_clock" if age < 0 else "stale" if age > TTL_SECONDS * 10**9 else None,
                     retained_count=len(rows), last_sequence=rows[0][0], last_captured_ns=rows[0][1],
                     events=[dict(zip(("sequence", "captured_ns", "hook_event", "session_ref", "tool_category"), row))
                             for row in rows[:limit]])
    except FileNotFoundError:
        pass
    except (HookError, OSError, sqlite3.Error, ValueError, TypeError, RecursionError, OverflowError) as error:
        reason = str(error) if isinstance(error, HookError) else "invalid_source"
        value.update(state="invalid", reason=reason)
    return value


def _stdin(fd):
    deadline = time.monotonic() + READ_SECONDS
    chunks, count = [], 0
    while count <= MAX_INPUT_BYTES:
        remaining = deadline - time.monotonic()
        _require(remaining > 0, "input_timeout")
        if not select.select([fd], [], [], remaining)[0]:
            raise HookError("input_timeout")
        chunk = os.read(fd, min(65536, MAX_INPUT_BYTES + 1 - count))
        if not chunk:
            return _json(b"".join(chunks))
        chunks.append(chunk)
        count += len(chunk)
    raise HookError("input_too_large")


def main():
    try:
        capture(Path(__file__).absolute().parent, _stdin(sys.stdin.fileno()))
    except BaseException:
        # Hook integrations must never prevent the harness from proceeding. Raw
        # input, paths, exceptions and hook protocol output must not be emitted.
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
