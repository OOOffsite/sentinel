"""Recoverable, explicitly offline, binding-only journal configuration transitions.

Prepared files are not a committed transition. The operation row and epoch are
committed together in SQLite; receipt.json can subsequently be repaired from that
row. This module never starts a Store, collector, server or exporter.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
import uuid
from pathlib import Path

MARKER = "sentinel:config-epochs:1"
VERSION = "1.0.0"
EPOCHS = "sentinel_config_epochs"
OPERATIONS = "sentinel_config_operations"
MAX_JSON = 1024 * 1024
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_PLAN_KEYS = {
    "schema_version", "operation_id", "kind", "rollback_of", "db_path",
    "config_path", "operation_dir", "old_config", "new_config", "old_digest",
    "new_digest", "expected_generation", "start_seq", "journal_revision",
}
_ARTIFACTS = ("plan.json", "config.json", "backup.sqlite3", "receipt.json")


class MigrationError(ValueError):
    """A reviewed offline transition cannot be performed as requested."""


class ConfigGenerationChanged(sqlite3.OperationalError):
    """An already-open reader/writer belongs to another configuration generation."""


def _checkpoint(stage):
    """No-op crash-injection seam for deterministic recovery tests."""


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise MigrationError("duplicate JSON key")
        result[key] = value
    return result


def _loads(raw):
    try:
        return json.loads(raw, object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(MigrationError("invalid JSON constant")))
    except (TypeError, ValueError, RecursionError) as error:
        raise MigrationError("invalid migration JSON") from error


def _config(value):
    # Import lazily: Store imports these helpers, and validation stays canonical.
    try:
        try:
            from .sentinel import validate_config
        except ImportError:
            from sentinel import validate_config
        return validate_config(_loads(_canonical(value)))
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
        raise MigrationError("invalid Sentinel configuration") from error


def _uuid(value):
    try:
        parsed = uuid.UUID(value)
    except (ValueError, TypeError, AttributeError) as error:
        raise MigrationError("invalid operation ID") from error
    if parsed.version != 4 or str(parsed) != value:
        raise MigrationError("invalid operation ID")
    return value


def _absolute(value):
    try:
        path = Path(os.path.abspath(os.fspath(value)))
    except (ValueError, TypeError) as error:
        raise MigrationError("invalid migration path") from error
    if path.resolve(strict=False) != path:
        raise MigrationError("symlink paths are not allowed")
    return path


def _file(path, *, private=False, links=1):
    path = _absolute(path)
    try:
        info = path.lstat()
    except OSError as error:
        raise MigrationError("required file is unavailable") from error
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != links:
        raise MigrationError("file must be regular and unaliased")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise MigrationError("file owner does not match the operator")
    if private and stat.S_IMODE(info.st_mode) != 0o600:
        raise MigrationError("operation artifact must have mode 0600")
    return path


def _read_json(path, *, private=False, links=1):
    path = _file(path, private=private, links=links)
    if path.stat().st_size > MAX_JSON:
        raise MigrationError("migration JSON exceeds the byte bound")
    with path.open("rb") as handle:
        raw = handle.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON:
        raise MigrationError("migration JSON exceeds the byte bound")
    return _loads(raw)


def _connect(path, *, write=False, links=1):
    path = _file(path, links=links)
    connection = sqlite3.connect(path.as_uri() + ("?mode=rw" if write else "?mode=ro"),
                                 uri=True, timeout=1.0, isolation_level=None)
    connection.execute("PRAGMA trusted_schema=OFF")
    if not write:
        connection.execute("PRAGMA query_only=ON")
    return connection


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def _typed(value):
    if value is None:
        return ["null"]
    if isinstance(value, bytes):
        return ["blob", value.hex()]
    if isinstance(value, float):
        return ["real", value.hex()]
    if isinstance(value, int):
        return ["integer", str(value)]
    return ["text", value]


def logical_revision(connection):
    """Hash logical schema and every table row, streaming in deterministic order.

    Page layout, WAL placement and journal mode do not change this revision.
    Schema, sqlite_sequence, metadata, native/evidence state and user/application
    versions do. Callers with a transaction retain it; otherwise own a read one.
    """
    owned = not connection.in_transaction
    if owned:
        connection.execute("BEGIN")
    try:
        digest = hashlib.sha256()
        def feed(value):
            encoded = _canonical(value).encode()
            digest.update(str(len(encoded)).encode() + b":" + encoded)
        feed(["sentinel.logical-sqlite", 1])
        for name in ("application_id", "user_version", "encoding"):
            feed([name, connection.execute("PRAGMA " + name).fetchone()[0]])
        schema = connection.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type COLLATE BINARY,name COLLATE BINARY").fetchall()
        for row in schema:
            feed(["schema", list(row)])
        for kind, name, _table, _sql in schema:
            if kind != "table":
                continue
            extended = connection.execute("PRAGMA table_xinfo(" + _quote(name) + ")").fetchall()
            columns = [row[1] for row in extended if row[6] != 1] if extended else [row[1] for row in connection.execute("PRAGMA table_info(" + _quote(name) + ")")]
            if not columns:
                raise MigrationError("journal table has no readable columns")
            select = ",".join(_quote(column) for column in columns)
            order = ",".join("typeof(" + _quote(column) + ")," + _quote(column) + " COLLATE BINARY" for column in columns)
            feed(["table", name, columns])
            for row in connection.execute("SELECT " + select + " FROM " + _quote(name) + " ORDER BY " + order):
                feed([_typed(value) for value in row])
        return digest.hexdigest()
    finally:
        if owned and connection.in_transaction:
            connection.rollback()


def _layout(connection):
    present = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('meta',?,?)", (EPOCHS, OPERATIONS))}
    if "meta" not in present:
        if present:
            raise MigrationError("configuration epoch metadata is incomplete")
        return True, None
    rows = connection.execute("SELECT value FROM meta WHERE key='config'").fetchall()
    if len(rows) > 1:
        raise MigrationError("configuration metadata is ambiguous")
    value = rows[0][0] if rows else None
    if value == MARKER:
        if present != {"meta", EPOCHS, OPERATIONS}:
            raise MigrationError("configuration epoch tables are missing")
        return False, None
    if EPOCHS in present or OPERATIONS in present or value is not None and (not isinstance(value, str) or not _HEX.fullmatch(value)):
        raise MigrationError("unknown journal configuration format")
    return True, value


def read_config_state(connection):
    """Read and validate stored epoch state; no schema or files are created."""
    legacy, digest = _layout(connection)
    if legacy:
        return {"legacy": True, "generation": 0, "active_config": None, "active_digest": digest}
    rows = connection.execute("SELECT generation,start_seq,operation_id,config_digest,config_json FROM sentinel_config_epochs ORDER BY generation")
    previous = None
    expected = 0
    boundary = 0
    for generation, start_seq, operation_id, digest, raw in rows:
        config = _config(_loads(raw))
        if generation != expected or type(start_seq) is not int or start_seq < boundary or digest != _digest(config):
            raise MigrationError("invalid configuration epoch chain")
        if generation == 0:
            if start_seq != 0 or operation_id is not None:
                raise MigrationError("invalid base configuration epoch")
        else:
            _uuid(operation_id)
            operation = _operation(connection, operation_id)
            if not operation or operation["receipt"]["generation"] != generation or operation["plan"]["start_seq"] != start_seq or operation["plan"]["old_config"] != previous or operation["plan"]["new_config"] != config:
                raise MigrationError("configuration epoch operation is inconsistent")
        previous, boundary, expected = config, start_seq, expected + 1
    if expected < 2 or connection.execute("SELECT COUNT(*) FROM sentinel_config_operations").fetchone()[0] != expected - 1:
        raise MigrationError("configuration epoch chain is incomplete")
    return {"legacy": False, "generation": expected - 1, "active_config": previous, "active_digest": _digest(previous)}


def guard_generation(connection, expected):
    """Constant-size indexed generation check inside the caller's transaction."""
    try:
        if not connection.in_transaction or type(expected) is not int or expected < 0:
            raise MigrationError("configuration generation requires a transaction")
        legacy, _digest_value = _layout(connection)
        generation = 0 if legacy else connection.execute("SELECT generation FROM sentinel_config_epochs ORDER BY generation DESC LIMIT 1").fetchone()[0]
        if generation != expected or not legacy and generation < 1:
            raise MigrationError("configuration generation changed")
    except (MigrationError, TypeError, IndexError) as error:
        raise ConfigGenerationChanged("journal configuration generation changed; reopen with the committed config") from error


def config_at(connection, cursor, current_config):
    """Return historical config for a replay cursor, or active config for None."""
    legacy, _digest_value = _layout(connection)
    if legacy:
        return _config(current_config)
    if cursor is None:
        row = connection.execute("SELECT config_json,config_digest FROM sentinel_config_epochs ORDER BY generation DESC LIMIT 1").fetchone()
    else:
        if type(cursor) is not int or cursor < 0:
            raise MigrationError("invalid replay cursor")
        row = connection.execute("SELECT config_json,config_digest FROM sentinel_config_epochs WHERE start_seq<=? ORDER BY start_seq DESC,generation DESC LIMIT 1", (cursor,)).fetchone()
    if not row:
        raise MigrationError("configuration epoch is unavailable")
    config = _config(_loads(row[0]))
    if _digest(config) != row[1]:
        raise MigrationError("configuration epoch digest is invalid")
    return config


def _validate_plan(plan):
    if not isinstance(plan, dict) or set(plan) != _PLAN_KEYS or plan["schema_version"] != VERSION:
        raise MigrationError("unsupported migration plan")
    _uuid(plan["operation_id"])
    if plan["kind"] == "binding_rollback":
        _uuid(plan["rollback_of"])
    elif plan["kind"] != "binding_transition" or plan["rollback_of"] is not None:
        raise MigrationError("invalid migration kind")
    for key in ("expected_generation", "start_seq"):
        upper = 9223372036854775806 if key == "expected_generation" else 9223372036854775807
        if type(plan[key]) is not int or plan[key] < (1 if key == "start_seq" else 0) or plan[key] > upper:
            raise MigrationError("invalid migration sequence")
    for key in ("db_path", "config_path", "operation_dir"):
        if not isinstance(plan[key], str) or not os.path.isabs(plan[key]) or os.path.normpath(plan[key]) != plan[key]:
            raise MigrationError("plan paths must be normalized absolute paths")
    old, new = _config(plan["old_config"]), _config(plan["new_config"])
    if old == new:
        raise MigrationError("no configuration transition is needed")
    if {k: v for k, v in old.items() if k != "bindings"} != {k: v for k, v in new.items() if k != "bindings"}:
        raise MigrationError("only bindings may change")
    if plan["old_digest"] != _digest(old) or plan["new_digest"] != _digest(new) or not isinstance(plan["journal_revision"], str) or not _HEX.fullmatch(plan["journal_revision"]):
        raise MigrationError("invalid migration digest")
    if len(_canonical(plan).encode()) > MAX_JSON:
        raise MigrationError("migration plan exceeds byte bound")
    return _loads(_canonical(plan))


def _paths(plan):
    db, config, directory = (_absolute(plan[key]) for key in ("db_path", "config_path", "operation_dir"))
    _file(db)
    _file(config)
    if db == config or os.path.samefile(db, config) or db.is_relative_to(directory) or config.is_relative_to(directory):
        raise MigrationError("migration paths alias journal or source config")
    if not directory.parent.is_dir():
        raise MigrationError("operation directory parent must already exist")
    return db, config, directory


def _start_seq(connection):
    value = connection.execute("SELECT COALESCE(MAX(seq),0) FROM records").fetchone()[0]
    if type(value) is not int or not 0 <= value < 9223372036854775807:
        raise MigrationError("journal sequence is invalid or exhausted")
    return value + 1


def preview(db, config_path, bindings, operation_dir):
    """Return a closed plan without creating files, opening a Store or mutating SQL."""
    db, config_path, directory = _absolute(db), _absolute(config_path), _absolute(operation_dir)
    old = _config(_read_json(config_path))
    new = _config({**old, "bindings": bindings})
    connection = _connect(db)
    try:
        connection.execute("BEGIN")
        has_projection=connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sentinel_state'").fetchone()
        projection=connection.execute("SELECT version FROM sentinel_state WHERE id=1").fetchone() if has_projection else None
        if projection and projection[0]==1001:raise MigrationError("archive journals require an archive-aware configuration migration; binding preview unavailable")
        state = read_config_state(connection)
        if state["active_digest"] != _digest(old) or not state["legacy"] and state["active_config"] != old:
            raise MigrationError("source config does not match the active journal")
        plan = _validate_plan({"schema_version": VERSION, "operation_id": str(uuid.uuid4()), "kind": "binding_transition", "rollback_of": None, "db_path": str(db), "config_path": str(config_path), "operation_dir": str(directory), "old_config": old, "new_config": new, "old_digest": _digest(old), "new_digest": _digest(new), "expected_generation": state["generation"], "start_seq": _start_seq(connection), "journal_revision": logical_revision(connection)})
        _paths(plan)
        return plan
    except sqlite3.Error as error:
        raise MigrationError("journal cannot be previewed") from error
    finally:
        connection.close()


def _receipt(plan):
    directory = Path(plan["operation_dir"])
    return {"schema_version": VERSION, "operation_id": plan["operation_id"], "state": "committed", "generation": plan["expected_generation"] + 1, "start_seq": plan["start_seq"], "old_digest": plan["old_digest"], "new_digest": plan["new_digest"], "plan_digest": _digest(plan), "reviewed_journal_revision": plan["journal_revision"], "config_path": str(directory / "config.json"), "backup_path": str(directory / "backup.sqlite3"), "restart_required": True, "runtime_verified": False}


def _operation(connection, operation_id):
    exists = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (OPERATIONS,)).fetchone()
    if not exists:
        return None
    row = connection.execute("SELECT plan_json,receipt_json FROM sentinel_config_operations WHERE operation_id=?", (operation_id,)).fetchone()
    if not row:
        return None
    plan, receipt = _validate_plan(_loads(row[0])), _loads(row[1])
    if plan["operation_id"] != operation_id or receipt != _receipt(plan):
        raise MigrationError("operation record is inconsistent")
    return {"plan": plan, "receipt": receipt}


def _sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _temporary_pattern(operation_id):
    return re.compile(r"\.(?:write|backup)\." + re.escape(operation_id) + r"\.[0-9a-f-]{36}\.tmp(?:-journal|-wal|-shm)?\Z")


def _recover_publication(plan, directory):
    """Finish only verified link-to-target publication interrupted before unlink.

    Both links must be inside this operation's private directory, have the exact
    expected contents, and account for the inode's entire link count. Unrelated
    hardlinks are refused; no foreign file is removed or overwritten.
    """
    expected = {"plan.json": plan, "config.json": plan["new_config"], "receipt.json": _receipt(plan)}
    for name in _ARTIFACTS:
        target = directory / name
        if not target.exists() or target.is_symlink() or target.lstat().st_nlink != 2:
            continue
        info = target.lstat()
        prefix = ".backup." if name == "backup.sqlite3" else ".write."
        twins = [child for child in directory.iterdir() if child.name.startswith(prefix + plan["operation_id"] + ".") and child.name.endswith(".tmp") and not child.is_symlink() and (child.lstat().st_dev, child.lstat().st_ino) == (info.st_dev, info.st_ino)]
        if len(twins) != 1:
            raise MigrationError("operation artifact has foreign hardlinks")
        _file(target, private=True, links=2)
        _file(twins[0], private=True, links=2)
        if name == "backup.sqlite3":
            valid = _backup_revision(target, links=2) == plan["journal_revision"]
        else:
            valid = _read_json(target, private=True, links=2) == expected[name] and target.read_bytes() == (_canonical(expected[name]) + "\n").encode()
        if not valid:
            raise MigrationError("interrupted publication does not match the reviewed request")
        twins[0].unlink()
        _sync_directory(directory)


def _directory(plan, *, create=True, repair=True):
    directory = _absolute(plan["operation_dir"])
    if not directory.exists() and create:
        directory.mkdir(mode=0o700)
        _sync_directory(directory.parent)
    if not directory.exists():
        return None
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o700 or hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise MigrationError("operation directory must be private and owned")
    temporary = _temporary_pattern(plan["operation_id"])
    for child in directory.iterdir():
        if child.name not in _ARTIFACTS and not temporary.fullmatch(child.name):
            raise MigrationError("operation directory contains foreign artifacts")
    existing = directory / "plan.json"
    if existing.exists():
        links = existing.lstat().st_nlink if repair and existing.lstat().st_nlink == 2 else 1
        if _read_json(existing, private=True, links=links) != plan:
            raise MigrationError("operation directory belongs to a different request")
    elif any((directory / name).exists() or (directory / name).is_symlink() for name in _ARTIFACTS):
        raise MigrationError("operation artifacts have no owning plan")
    if repair:
        _recover_publication(plan, directory)
    for child in directory.iterdir():
        _file(child, private=True)
    receipt_path = directory / "receipt.json"
    if receipt_path.exists() and (_read_json(receipt_path, private=True) != _receipt(plan) or receipt_path.read_bytes() != (_canonical(_receipt(plan)) + "\n").encode()):
        raise MigrationError("operation receipt belongs to a different request")
    return directory


def _publish(temporary, target):
    """Atomic no-clobber creation, followed by durable staging-name removal."""
    try:
        os.link(temporary, target, follow_symlinks=False)
    except FileExistsError as error:
        raise MigrationError("refusing to overwrite a concurrently created artifact") from error
    temporary.unlink()
    _sync_directory(target.parent)


def _ensure_json(path, value, operation_id):
    raw = (_canonical(value) + "\n").encode()
    if path.exists():
        if _read_json(path, private=True) != value or path.read_bytes() != raw:
            raise MigrationError("refusing to overwrite a foreign operation artifact")
        return
    temporary = path.parent / (".write." + operation_id + "." + str(uuid.uuid4()) + ".tmp")
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        _publish(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _backup_revision(path, *, links=1):
    _file(path, private=True, links=links)
    connection = _connect(path, links=links)
    try:
        if connection.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise MigrationError("backup integrity check failed")
        return logical_revision(connection)
    finally:
        connection.close()


def _prepare_backup(plan, directory):
    target = directory / "backup.sqlite3"
    if target.exists():
        if _backup_revision(target) != plan["journal_revision"]:
            raise MigrationError("existing backup does not match the reviewed revision")
        return
    temporary = directory / (".backup." + plan["operation_id"] + "." + str(uuid.uuid4()) + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    os.close(fd)
    source = destination = None
    try:
        # The caller holds BEGIN IMMEDIATE on another connection. A read-only
        # backup connection sees the stable pretransition state including WAL.
        source = _connect(plan["db_path"])
        destination = sqlite3.connect(str(temporary), isolation_level=None)
        source.backup(destination, pages=128)
        destination.execute("PRAGMA journal_mode=DELETE")
        destination.close()
        destination = None
        if _backup_revision(temporary) != plan["journal_revision"]:
            raise MigrationError("backup revision does not match the reviewed journal")
        with temporary.open("rb") as handle:
            os.fsync(handle.fileno())
        _publish(temporary, target)
    finally:
        if source is not None:
            source.close()
        if destination is not None:
            destination.close()
        if temporary.exists():
            temporary.unlink()


def _transition(connection, plan, receipt):
    state = read_config_state(connection)
    if state["legacy"]:
        connection.execute("CREATE TABLE sentinel_config_epochs (generation INTEGER PRIMARY KEY CHECK(generation>=0),start_seq INTEGER NOT NULL CHECK(start_seq>=0),operation_id TEXT UNIQUE,config_digest TEXT NOT NULL,config_json TEXT NOT NULL)")
        connection.execute("CREATE INDEX sentinel_config_epochs_cursor ON sentinel_config_epochs(start_seq,generation)")
        connection.execute("CREATE TABLE sentinel_config_operations (operation_id TEXT PRIMARY KEY,plan_json TEXT NOT NULL,receipt_json TEXT NOT NULL)")
        for table in (EPOCHS, OPERATIONS):
            for action in ("UPDATE", "DELETE"):
                connection.execute("CREATE TRIGGER " + table + "_no_" + action.lower() + " BEFORE " + action + " ON " + table + " BEGIN SELECT RAISE(ABORT,'configuration history is append-only'); END")
        connection.execute("INSERT INTO sentinel_config_epochs VALUES(0,0,NULL,?,?)", (plan["old_digest"], _canonical(plan["old_config"])))
        connection.execute("UPDATE meta SET value=? WHERE key='config'", (MARKER,))
    connection.execute("INSERT INTO sentinel_config_operations VALUES(?,?,?)", (plan["operation_id"], _canonical(plan), _canonical(receipt)))
    connection.execute("INSERT INTO sentinel_config_epochs VALUES(?,?,?,?,?)", (receipt["generation"], plan["start_seq"], plan["operation_id"], plan["new_digest"], _canonical(plan["new_config"])))


def commit(plan, *, offline=False):
    """Commit an exact reviewed plan; retry repairs prepared files/receipt safely."""
    if offline is not True:
        raise MigrationError("explicit offline confirmation is required")
    plan = _validate_plan(plan)
    db, source_config, _output = _paths(plan)
    if _config(_read_json(source_config)) != plan["old_config"]:
        raise MigrationError("source configuration changed after preview")
    connection = _connect(db, write=True)
    try:
        connection.execute("BEGIN IMMEDIATE")
        recorded = _operation(connection, plan["operation_id"])
        if recorded and recorded["plan"] != plan:
            raise MigrationError("operation ID was already used for another request")
        if not recorded:
            state = read_config_state(connection)
            if state["generation"] != plan["expected_generation"] or state["active_digest"] != plan["old_digest"] or _start_seq(connection) != plan["start_seq"] or logical_revision(connection) != plan["journal_revision"]:
                raise MigrationError("journal changed after preview")
            if plan["rollback_of"] is not None:
                active = connection.execute("SELECT operation_id FROM sentinel_config_epochs ORDER BY generation DESC LIMIT 1").fetchone()
                if not active or active[0] != plan["rollback_of"]:
                    raise MigrationError("rollback target is no longer active")
                target = _operation(connection, plan["rollback_of"])
                if not target or plan["new_config"] != target["plan"]["old_config"]:
                    raise MigrationError("rollback must exactly reverse the active binding transition")
        directory = _directory(plan)
        _ensure_json(directory / "plan.json", plan, plan["operation_id"])
        _checkpoint("after_plan")
        _ensure_json(directory / "config.json", plan["new_config"], plan["operation_id"])
        _checkpoint("after_config")
        if not recorded:
            _prepare_backup(plan, directory)
        elif not (directory / "backup.sqlite3").exists() or _backup_revision(directory / "backup.sqlite3") != plan["journal_revision"]:
            raise MigrationError("committed operation backup is missing or invalid")
        _checkpoint("after_backup")
        receipt = recorded["receipt"] if recorded else _receipt(plan)
        if not recorded:
            _checkpoint("before_transition")
            if _config(_read_json(source_config)) != plan["old_config"]:
                raise MigrationError("source configuration changed during preparation")
            _directory(plan)
            _ensure_json(directory / "plan.json", plan, plan["operation_id"])
            _ensure_json(directory / "config.json", plan["new_config"], plan["operation_id"])
            _transition(connection, plan, receipt)
            connection.commit()
            _checkpoint("after_transition")
        else:
            connection.rollback()
        _checkpoint("before_receipt")
        _ensure_json(directory / "receipt.json", receipt, plan["operation_id"])
        return receipt
    except sqlite3.Error as error:
        raise MigrationError("journal migration transaction failed") from error
    finally:
        if connection.in_transaction:
            connection.rollback()
        connection.close()


def _artifact_status(plan, receipt=None):
    directory = Path(plan["operation_dir"])
    result = {}
    try:
        _directory(plan, create=False, repair=False)
        directory_valid = True
    except (MigrationError, OSError):
        directory_valid = False
    expected = {"plan.json": plan, "config.json": plan["new_config"], "receipt.json": receipt or _receipt(plan)}
    for name in _ARTIFACTS:
        path = directory / name
        try:
            if not path.exists() and not path.is_symlink():
                result[name] = "missing"
            elif not directory_valid:
                result[name] = "invalid"
            elif name == "backup.sqlite3":
                result[name] = "valid" if _backup_revision(path) == plan["journal_revision"] else "invalid"
            else:
                result[name] = "valid" if _read_json(path, private=True) == expected[name] and path.read_bytes() == (_canonical(expected[name]) + "\n").encode() else "invalid"
        except (MigrationError, OSError, sqlite3.Error):
            result[name] = "invalid"
    return result


def reconcile(db, operation_id, *, operation_dir=None):
    """Read-only operation truth; optional directory locates uncommitted artifacts."""
    db = _file(db)
    _uuid(operation_id)
    connection = _connect(db)
    try:
        connection.execute("BEGIN")
        state = read_config_state(connection)
        operation = _operation(connection, operation_id)
        if operation:
            plan, receipt = operation["plan"], operation["receipt"]
            if plan["db_path"] != str(db) or operation_dir is not None and str(_absolute(operation_dir)) != plan["operation_dir"]:
                raise MigrationError("operation lookup scope mismatch")
            return {**receipt, "state": "committed" if receipt["generation"] == state["generation"] else "superseded", "current_generation": state["generation"], "artifacts": _artifact_status(plan, receipt)}
        result = {"schema_version": VERSION, "operation_id": operation_id, "state": "uncommitted", "current_generation": state["generation"], "artifacts": "unknown", "restart_required": False, "runtime_verified": False}
        if operation_dir is None:
            return result
        directory = _absolute(operation_dir)
        path = directory / "plan.json"
        if not path.exists() and not path.is_symlink():
            return {**result, "artifacts": {name: "invalid" if (directory / name).exists() or (directory / name).is_symlink() else "missing" for name in _ARTIFACTS}}
        plan = _validate_plan(_read_json(path, private=True))
        if plan["operation_id"] != operation_id or plan["db_path"] != str(db) or plan["operation_dir"] != str(directory):
            raise MigrationError("prepared operation lookup scope mismatch")
        artifacts = _artifact_status(plan)
        prepared = all(artifacts[name] == "valid" for name in ("plan.json", "config.json", "backup.sqlite3"))
        return {**result, "state": "prepared" if prepared else "uncommitted", "artifacts": artifacts}
    except sqlite3.Error as error:
        raise MigrationError("journal operation cannot be reconciled") from error
    finally:
        connection.close()


def rollback(db, operation_id, config_path, operation_dir):
    """Preview an inverse binding epoch, preserving all records and prior epochs."""
    db = _file(db)
    _uuid(operation_id)
    connection = _connect(db)
    try:
        connection.execute("BEGIN")
        state = read_config_state(connection)
        operation = _operation(connection, operation_id)
        if not operation or state["legacy"] or operation["receipt"]["generation"] != state["generation"]:
            raise MigrationError("only the active configuration operation can be rolled back")
        bindings = operation["plan"]["old_config"]["bindings"]
    except sqlite3.Error as error:
        raise MigrationError("rollback operation cannot be read") from error
    finally:
        connection.close()
    plan = preview(db, config_path, bindings, operation_dir)
    plan.update(kind="binding_rollback", rollback_of=operation_id)
    return _validate_plan(plan)
