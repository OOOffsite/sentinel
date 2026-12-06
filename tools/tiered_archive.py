"""Opt-in local seven-day observation archive; no service or storage activation.

DuckDB's maintained Parquet implementation owns encoding and cold queries. The
existing Store owns all projection semantics. A migrated journal is deliberately
incompatible with the legacy Store: its raw rows may have left SQLite.
"""
from __future__ import annotations

from contextlib import contextmanager, closing
from dataclasses import dataclass
import fcntl
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import tempfile
import threading
import time
import uuid

try:
    from . import sentinel, native_evidence
except ImportError:
    import sentinel, native_evidence

DUCKDB_VERSION = "2.0.1"
VERSION = "1.0.0"
PROJECTION_VERSION = 1001
RETENTION_NS = 7 * 86400 * 10**9
MAX_INTEGER = 9007199254740991
MAX_RECORD_BYTES = 65536
COLS = "seq,identity,received_ns,record,kind,node,name,label,observed_ns"
TYPES = "seq BIGINT,identity VARCHAR,received_ns VARCHAR,record VARCHAR,kind VARCHAR,node VARCHAR,name VARCHAR,label VARCHAR,observed_ns VARCHAR"
FIELDS = COLS.split(",")
HASH = re.compile(r"[0-9a-f]{64}\Z")


class ArchiveUnavailable(sqlite3.OperationalError):
    """Fixed failures mean incomplete/unavailable coverage, never empty history."""


@dataclass(frozen=True)
class Limits:
    max_scan_bytes: int = 64 * 1024 * 1024
    max_database_bytes: int = 128 * 1024 * 1024
    max_rows: int = 100000
    batch_rows: int = 10000
    max_objects: int = 256
    query_seconds: float = 5.0
    readers: int = 2

    def __post_init__(self):
        for key in ("max_scan_bytes", "max_database_bytes", "max_rows", "batch_rows", "max_objects", "readers"):
            if type(getattr(self, key)) is not int or getattr(self, key) < 1:
                raise ValueError("invalid archive limit")
        if self.batch_rows > self.max_rows or type(self.query_seconds) not in (int, float) or not 0 < self.query_seconds <= 60:
            raise ValueError("invalid archive limit")


@dataclass(frozen=True)
class HistoryQuery:
    project_id: str
    namespace: str
    after: int = 0
    limit: int = 100
    through: int | None = None
    kind: str | None = None
    node: str | None = None

    def validate(self, config):
        if self.project_id != config["project_id"] or self.namespace != config["namespace"]:
            raise ValueError("archive scope mismatch")
        for value in (self.after, self.through):
            if value is not None and (type(value) is not int or not 0 <= value <= MAX_INTEGER):
                raise ValueError("invalid archive cursor")
        if type(self.limit) is not int or not 1 <= self.limit <= 500:
            raise ValueError("invalid archive limit")
        if self.through is not None and self.through < self.after:
            raise ValueError("invalid archive cursor range")
        if self.kind not in (None, "metric", "log"):
            raise ValueError("invalid archive kind")
        if self.node is not None:
            if not isinstance(self.node, str) or not 1 <= len(self.node) <= 256:
                raise ValueError("invalid archive node")
            sentinel.token(self.node)


def _checkpoint(stage):
    """Deterministic interruption seam used by recovery tests."""


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _clock(value):
    if type(value) is not int or not 0 <= value <= 18446744073709551615:
        raise ValueError("invalid archive clock")
    return value


def _absolute(value):
    path = Path(os.path.abspath(os.fspath(value)))
    if path.resolve(strict=False) != path:
        raise ValueError("archive paths must not contain symlinks")
    return path


def _fsync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def _publish_directory(source,destination):
    """Use the platform's atomic no-replace rename; preserve staging on failure."""
    libc=ctypes.CDLL(None,use_errno=True)
    if sys.platform=='darwin' and hasattr(libc,'renamex_np'):
        fn=libc.renamex_np;fn.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_uint];fn.restype=ctypes.c_int
        result=fn(os.fsencode(source),os.fsencode(destination),4)  # RENAME_EXCL
    elif sys.platform.startswith('linux') and hasattr(libc,'renameat2'):
        fn=libc.renameat2;fn.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint];fn.restype=ctypes.c_int
        result=fn(-100,os.fsencode(source),-100,os.fsencode(destination),1)  # AT_FDCWD, RENAME_NOREPLACE
    else:
        raise ArchiveUnavailable('atomic destination publication unsupported')
    if result!=0:raise ArchiveUnavailable('migration destination publication refused')


def _write_json(path, value):
    part = path.with_name(path.name + "." + uuid.uuid4().hex + ".pending")
    with part.open("x", encoding="utf-8") as handle:
        handle.write(_canonical(value) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(part, path)
    _fsync_dir(path.parent)


def _read_file(path, maximum):
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
            before = os.fstat(handle.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size > maximum:
                raise ArchiveUnavailable("archive size or type unavailable")
            value = handle.read(maximum + 1)
            after = os.fstat(handle.fileno())
            if len(value) > maximum or (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
                raise ArchiveUnavailable("archive changed during read")
            return value
    except OSError as error:
        raise ArchiveUnavailable("archive object unavailable") from error


def _json_file(path, maximum=65536):
    try:
        return json.loads(_read_file(path, maximum), object_pairs_hook=native_evidence.strict_object)
    except (ValueError, TypeError, RecursionError) as error:
        raise ArchiveUnavailable("archive manifest invalid") from error


def _hash_file(path, maximum):
    return hashlib.sha256(_read_file(path, maximum)).hexdigest()


def _deadline(deadline):
    if time.monotonic() >= deadline:
        raise ArchiveUnavailable("archive query deadline exceeded")


@contextmanager
def _duck(limits, paths=(), *, deadline=None):
    deadline = deadline or time.monotonic() + limits.query_seconds
    _deadline(deadline)
    try:
        import duckdb
    except ImportError as error:
        raise ArchiveUnavailable("archive dependency unavailable") from error
    if duckdb.__version__ != DUCKDB_VERSION:
        raise ArchiveUnavailable("archive dependency version unqualified")
    connection = duckdb.connect(":memory:", config={
        "threads": "1", "memory_limit": "128MB", "max_temp_directory_size": "0B",
        "autoinstall_known_extensions": "false", "autoload_known_extensions": "false",
        "allow_unsigned_extensions": "false", "allow_community_extensions": "false"})
    timer = None
    try:
        # Only private verified copies or a private output file may be accessed.
        connection.execute("SET allowed_paths = ?", [[str(path) for path in paths]])
        connection.execute("SET enable_external_access = false")
        timer = threading.Timer(max(0.001, deadline - time.monotonic()), connection.interrupt)
        timer.daemon = True
        timer.start()
        yield connection
    except ArchiveUnavailable:
        raise
    except Exception as error:
        raise ArchiveUnavailable("archive query unavailable") from error
    finally:
        if timer is not None:
            timer.cancel()
            timer.join()
        connection.close()


def _validate_rows(rows, namespace):
    previous = 0
    for row in rows:
        seq, identity, received, raw, kind, node, name, label, observed = row
        if type(seq) is not int or not previous < seq <= MAX_INTEGER:
            raise ArchiveUnavailable("archive cursor integrity failure")
        previous = seq
        if not isinstance(raw, str) or len(raw.encode()) > MAX_RECORD_BYTES:
            raise ArchiveUnavailable("archive record bound exceeded")
        try:
            record = json.loads(raw, object_pairs_hook=native_evidence.strict_object)
            sentinel.decimal(received)
            sentinel.decimal(observed)
            if (set(record) != {"kind", "namespace", "instance", "observed_ns", "name", "value", "data"}
                    or record["namespace"] != namespace or record["kind"] != kind
                    or record["observed_ns"] != observed or record["name"] != name
                    or record["data"].get("node_id") != node or record["data"].get("label", "") != label
                    or not isinstance(identity, str) or not HASH.fullmatch(identity)
                    or sentinel.digest(record) != identity or kind not in {"metric", "log"}):
                raise ValueError()
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
            raise ArchiveUnavailable("archive record integrity failure") from error


MANIFEST_KEYS = {"schema_version", "format", "project_id", "namespace", "dataset_id", "generation",
                 "object", "sha256", "bytes", "rows", "first_seq", "last_seq", "content_sha256",
                 "received_min_ns", "received_max_ns", "cutoff_ns", "created_ns", "high_watermark",
                 "verification", "duckdb_version"}


def _validate_manifest(value, config, dataset_id):
    if not isinstance(value, dict) or set(value) != MANIFEST_KEYS:
        raise ArchiveUnavailable("archive manifest invalid")
    if (value["schema_version"] != VERSION or value["format"] != "parquet-zstd"
            or value["project_id"] != config["project_id"] or value["namespace"] != config["namespace"]
            or value["dataset_id"] != dataset_id or value["verification"] != "full_rows_and_replay"
            or value["duckdb_version"] != DUCKDB_VERSION):
        raise ArchiveUnavailable("archive binding invalid")
    for key in ("sha256", "content_sha256"):
        if not isinstance(value[key], str) or not HASH.fullmatch(value[key]):
            raise ArchiveUnavailable("archive manifest invalid")
    if value["object"] != value["sha256"] + ".parquet":
        raise ArchiveUnavailable("archive object path invalid")
    for key in ("generation", "bytes", "rows", "first_seq", "last_seq", "high_watermark"):
        if type(value[key]) is not int or not 1 <= value[key] <= MAX_INTEGER:
            raise ArchiveUnavailable("archive manifest invalid")
    if value["first_seq"] > value["last_seq"] or value["last_seq"] > value["high_watermark"]:
        raise ArchiveUnavailable("archive manifest invalid")
    try:
        for key in ("received_min_ns", "received_max_ns", "created_ns", "cutoff_ns"):
            sentinel.decimal(value[key])
        if not int(value["received_min_ns"]) <= int(value["received_max_ns"]) < int(value["cutoff_ns"]):
            raise ValueError()
    except (ValueError, TypeError):
        raise ArchiveUnavailable("archive receipt range invalid") from None
    return value


def _store_options(task_config, metric_details, recovery_config=None, recovery_interval=30, fleet_config=None):
    # These additive options are passed only when requested, preserving imports
    # against the legacy Store while the integration branch gains task/details.
    options = {}
    if task_config is not None:
        options["task_config"] = task_config
    if metric_details:
        options["metric_details"] = metric_details
    if recovery_config is not None:
        options["recovery_config"] = recovery_config
        options["recovery_interval"] = recovery_interval
    if fleet_config is not None:options["fleet_config"]=fleet_config
    return options


class ArchiveStore(sentinel.Store):
    """Existing Store projections over a bounded verified hot/cold read context.

Only migrate() creates this format. Metadata, native samples, independent source
revisions and replay indexes remain hot; only normalized observation raw rows move.
"""
    def __init__(self, directory, config, evidence_config=None, *, task_config=None, metric_details=False,
                 recovery_config=None, recovery_interval=30, fleet_config=None, archive_interval=None, limits=None):
        if archive_interval is not None and (type(archive_interval) is not int or not 5<=archive_interval<=600):raise ValueError("invalid archive interval")
        self.archive_interval=archive_interval
        self.directory = _absolute(directory)
        self.archive_dir = self.directory / "archives"
        self.limits = limits or Limits()
        self.readers = threading.BoundedSemaphore(self.limits.readers)
        if not self.directory.is_dir() or self.directory.is_symlink() or not self.archive_dir.is_dir() or self.archive_dir.is_symlink():
            raise ArchiveUnavailable("archive store unavailable")
        path = self.directory / "journal.sqlite3"
        if not path.is_file() or path.is_symlink():
            raise ArchiveUnavailable("archive store unavailable")
        with closing(sqlite3.connect(path)) as connection:
            try:
                version, project, namespace, dataset = connection.execute(
                    "SELECT version,project_id,namespace,dataset_id FROM archive_meta WHERE id=1").fetchone()
            except (sqlite3.Error, TypeError):
                raise ArchiveUnavailable("journal requires explicit archive migration") from None
            if version != VERSION or project != config["project_id"] or namespace != config["namespace"]:
                raise ArchiveUnavailable("archive binding invalid")
            self.dataset_id = dataset
        super().__init__(path, config, evidence_config, **_store_options(task_config, metric_details, recovery_config, recovery_interval, fleet_config))

    def collection_jobs(self):
        jobs=super().collection_jobs()
        if self.archive_interval is not None:
            def collect():
                self.check_generation()
                return self.archive_once()
            jobs["archive"]={"interval_seconds":self.archive_interval,"collect":collect}
        return jobs

    def _prepare_projection(self, connection):
        if connection.execute("SELECT version FROM sentinel_state WHERE id=1").fetchone() != (PROJECTION_VERSION,):
            raise ArchiveUnavailable("archive projection version invalid")

    @contextmanager
    def _hot(self, write=False, *, initialize=False):
        with super().db(write=write, _initialize=initialize) as connection:
            if connection.execute("SELECT version FROM sentinel_state WHERE id=1").fetchone() != (PROJECTION_VERSION,):
                raise ArchiveUnavailable("archive projection version changed")
            yield connection

    @contextmanager
    def db(self, write=False, *, _initialize=False):
        if write or _initialize:
            with self._hot(write, initialize=_initialize) as connection:
                yield connection
            return
        if not self.readers.acquire(blocking=False):
            raise ArchiveUnavailable("archive readers busy")
        try:
            with self._hot() as hot:
                deadline = time.monotonic() + self.limits.query_seconds
                rows, _, _ = self._cold(hot, deadline=deadline)
                memory = self._memory(hot, rows, deadline)
            try:
                yield memory
            finally:
                memory.close()
        finally:
            self.readers.release()

    def _catalog(self, connection):
        metadata = connection.execute("SELECT generation,last_clock_ns FROM archive_meta WHERE id=1").fetchone()
        rows = connection.execute("SELECT manifest FROM archive_objects ORDER BY generation LIMIT ?", (self.limits.max_objects + 1,)).fetchall()
        if len(rows) > self.limits.max_objects:
            raise ArchiveUnavailable("archive object bound exceeded")
        values = []
        for (raw,) in rows:
            try:
                value = _validate_manifest(json.loads(raw, object_pairs_hook=native_evidence.strict_object), self.config, self.dataset_id)
            except (ValueError, TypeError) as error:
                raise ArchiveUnavailable("archive catalog invalid") from error
            if value["generation"] != len(values) + 1:
                raise ArchiveUnavailable("archive catalog generation invalid")
            values.append(value)
        if metadata[0] != len(values):
            raise ArchiveUnavailable("archive catalog generation invalid")
        return values, metadata

    def _cold(self, connection, *, after=0, through=MAX_INTEGER, deadline=None):
        deadline = deadline or time.monotonic() + self.limits.query_seconds
        manifests, metadata = self._catalog(connection)
        selected = [v for v in manifests if v["last_seq"] > after and v["first_seq"] <= through]
        if sum(v["bytes"] for v in selected) > self.limits.max_scan_bytes or sum(v["rows"] for v in selected) > self.limits.max_rows:
            raise ArchiveUnavailable("archive scan bound exceeded")
        result = []
        decompressed = 0
        with tempfile.TemporaryDirectory(prefix="archive-read-") as folder:
            copies = []
            for value in selected:
                _deadline(deadline)
                path = self.archive_dir / value["object"]
                if _json_file(path.with_suffix(".manifest.json")) != value:
                    raise ArchiveUnavailable("archive manifest integrity failure")
                data = _read_file(path, self.limits.max_scan_bytes)
                if len(data) != value["bytes"] or hashlib.sha256(data).hexdigest() != value["sha256"]:
                    raise ArchiveUnavailable("archive checksum failure")
                copy = Path(folder) / value["object"]
                copy.write_bytes(data)
                copies.append(copy)
            if not copies:
                return [], manifests, metadata
            with _duck(self.limits, copies, deadline=deadline) as engine:
                for path, value in zip(copies, selected):
                    _deadline(deadline)
                    # Bound decompressed data before bringing rows into Python.
                    text_bytes = "+".join("OCTET_LENGTH(encode(COALESCE(" + key + ",'')))" for key in FIELDS[1:])
                    count, size, largest = engine.execute(f"SELECT COUNT(*),SUM({text_bytes}),MAX(OCTET_LENGTH(encode(record))) FROM read_parquet(?)", [str(path)]).fetchone()
                    decompressed += size or 0
                    if count != value["rows"] or size is None or decompressed > self.limits.max_scan_bytes or largest > MAX_RECORD_BYTES:
                        raise ArchiveUnavailable("archive decompressed bound exceeded")
                    rows = engine.execute(f"SELECT {COLS} FROM read_parquet(?) ORDER BY seq LIMIT ?", [str(path), self.limits.max_rows + 1]).fetchall()
                    _validate_rows(rows, self.config["namespace"])
                    if (len(rows) != value["rows"] or _digest(rows) != value["content_sha256"]
                            or rows[0][0] != value["first_seq"] or rows[-1][0] != value["last_seq"]
                            or str(min(int(r[2]) for r in rows)) != value["received_min_ns"]
                            or str(max(int(r[2]) for r in rows)) != value["received_max_ns"]):
                        raise ArchiveUnavailable("archive content integrity failure")
                    result.extend(row for row in rows if after < row[0] <= through)
        result.sort(key=lambda r: r[0])
        if len({r[0] for r in result}) != len(result) or len({r[1] for r in result}) != len(result):
            raise ArchiveUnavailable("archive duplicate identity failure")
        _deadline(deadline)
        return result, manifests, metadata

    def _memory(self, hot, cold, deadline):
        size = hot.execute("PRAGMA page_count").fetchone()[0] * hot.execute("PRAGMA page_size").fetchone()[0]
        count = hot.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        if size > self.limits.max_database_bytes or count + len(cold) > self.limits.max_rows:
            raise ArchiveUnavailable("archive replay bound exceeded")
        memory = sqlite3.connect(":memory:")
        try:
            hot.backup(memory, pages=256, progress=lambda *_: _deadline(deadline))
            page_size = memory.execute("PRAGMA page_size").fetchone()[0]
            memory.execute("PRAGMA max_page_count=" + str(max(1, self.limits.max_database_bytes // page_size)))
            memory.execute("BEGIN")
            memory.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10000)
            # Rehydration is a read context: retained state/indexes must not advance.
            for (name,) in memory.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='records'").fetchall():
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                    raise ArchiveUnavailable("archive trigger invalid")
                memory.execute('DROP TRIGGER "' + name + '"')
            for row in cold:
                existing = memory.execute(f"SELECT {COLS} FROM records WHERE seq=? OR identity=?", (row[0], row[1])).fetchall()
                if existing and existing != [row]:
                    raise ArchiveUnavailable("archive hot overlap integrity failure")
                memory.execute(f"INSERT OR IGNORE INTO records({COLS}) VALUES({','.join('?' for _ in FIELDS)})", row)
            _deadline(deadline)
            return memory
        except BaseException:
            memory.close()
            raise

    def history(self, after, limit):
        value = self.query_history(HistoryQuery(self.config["project_id"], self.config["namespace"], after, limit))
        return {key: value[key] for key in ("rows", "next_cursor", "has_more")}

    def query_history(self, query):
        if not isinstance(query, HistoryQuery):
            raise ValueError("typed archive query required")
        query.validate(self.config)
        if not self.readers.acquire(blocking=False):
            raise ArchiveUnavailable("archive readers busy")
        try:
            deadline = time.monotonic() + self.limits.query_seconds
            if sum(p.stat().st_size for p in (self.path,Path(str(self.path)+'-wal')) if p.exists())>self.limits.max_database_bytes:
                raise ArchiveUnavailable('hot database scan bound exceeded')
            with self._hot() as hot:
                hot.set_progress_handler(lambda: 1 if time.monotonic()>=deadline else 0,1000)
                high = hot.execute("SELECT cursor FROM sentinel_state WHERE id=1").fetchone()[0]
                through = high if query.through is None else query.through
                if through > high:
                    raise ValueError("cursor beyond journal")
                cold, _, metadata = self._cold(hot, after=query.after, through=through, deadline=deadline)
                clauses, args = ["seq>?", "seq<=?"], [query.after, through]
                if query.kind is not None:
                    clauses.append("kind=?"); args.append(query.kind)
                if query.node is not None:
                    clauses.append("node=?"); args.append(query.node)
                warm = hot.execute(f"SELECT {COLS} FROM records WHERE {' AND '.join(clauses)} ORDER BY seq LIMIT ?", [*args, query.limit + 1]).fetchall()
                _validate_rows(warm, self.config["namespace"])
                matches = {row[0]: (row, "cold") for row in cold if (query.kind is None or row[4] == query.kind) and (query.node is None or row[5] == query.node)}
                for row in warm:
                    if row[0] in matches and matches[row[0]][0] != row:
                        raise ArchiveUnavailable("archive hot overlap integrity failure")
                    matches[row[0]] = (row, "hot")
                selected = sorted(matches.values(), key=lambda item: item[0][0])
                page = selected[:query.limit]
                rows = [{"seq": row[0], "received_ns": row[2], **json.loads(row[3])} for row, _ in page]
                value = {"schema_version": VERSION, "project_id": query.project_id, "namespace": query.namespace,
                         "catalog_generation": metadata[0], "high_watermark": through, "rows": rows,
                         "next_cursor": rows[-1]["seq"] if rows else query.after, "has_more": len(selected) > query.limit,
                         "tiers": {tier: sum(origin == tier for _, origin in page) for tier in ("hot", "cold")},
                         "coverage": "complete_retained_range", "history_completeness": "unknown"}
                if len(_canonical(value).encode()) > 2 * 1024 * 1024:
                    raise ArchiveUnavailable("archive result bound exceeded")
                _deadline(deadline)
                return value
        finally:
            self.readers.release()

    def archive_status(self, now_ns=None):
        now = _clock(time.time_ns() if now_ns is None else now_ns)
        cutoff = str(max(0, now - RETENTION_NS))
        with self._hot() as hot:
            manifests, (generation, last) = self._catalog(hot)
            eligible = hot.execute("SELECT COUNT(*) FROM records WHERE LENGTH(received_ns)<? OR (LENGTH(received_ns)=? AND received_ns<?)", (len(cutoff), len(cutoff), cutoff)).fetchone()[0]
            hot_count = hot.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        return {"schema_version": VERSION, "project_id": self.config["project_id"], "namespace": self.config["namespace"],
                "catalog_generation": generation, "retention_days": 7, "hot_rows": hot_count,
                "archived_rows": sum(v["rows"] for v in manifests), "archive_bytes": sum(v["bytes"] for v in manifests),
                "eligible_hot_rows": eligible, "cutoff_ns": cutoff, "last_archive_clock_ns": last,
                "clock_regressed": last is not None and now < int(last), "cold_purge": "disabled",
                "archived_domains": ["observations"], "retained_hot_domains": ["native", "independent_sources", "tasks", "metric_details", "recovery", "fleet", "config_epochs", "replay_anchors", "dedupe"]}

    def _replay_digest(self, connection, cursors):
        return _digest([self.snapshot_via(connection, cursor) for cursor in sorted(set(cursors))])

    def snapshot_via(self, connection, cursor):
        observation = sentinel.Store.snapshot(self, cursor, connection)
        return {"observation": observation, "native": native_evidence.snapshot(connection, observation, False)}

    def _evict_published(self):
        # Publication and eviction are separate durable transactions. Recovery
        # verifies every published object again before resuming deletion.
        with self._hot(write=True) as hot:
            cold, _, _ = self._cold(hot)
            for row in cold:
                existing = hot.execute(f"SELECT {COLS} FROM records WHERE seq=? OR identity=?", (row[0], row[1])).fetchall()
                if existing and existing != [row]:
                    raise ArchiveUnavailable("archive hot overlap integrity failure")
                hot.execute("INSERT OR IGNORE INTO archive_identities(identity,seq) VALUES(?,?)", (row[1], row[0]))
                if hot.execute("SELECT seq FROM archive_identities WHERE identity=?", (row[1],)).fetchone() != (row[0],):
                    raise ArchiveUnavailable("archive dedupe integrity failure")
                hot.execute("DELETE FROM records WHERE seq=? AND identity=?", (row[0], row[1]))
            _checkpoint("before_eviction_commit")
        _checkpoint("after_eviction_commit")

    def archive_once(self, now_ns=None):
        now = _clock(time.time_ns() if now_ns is None else now_ns)
        with (self.directory / "archive.lock").open("a+b") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ArchiveUnavailable("archive operation busy") from None
            self._evict_published()
            with self._hot() as hot:
                manifests, (generation, last) = self._catalog(hot)
                if last is not None and now < int(last):
                    return self.archive_status(now)
                if generation >= self.limits.max_objects:
                    raise ArchiveUnavailable("archive object bound exceeded")
                cutoff = str(max(0, now - RETENTION_NS))
                rows = hot.execute(f"SELECT {COLS} FROM records WHERE LENGTH(received_ns)<? OR (LENGTH(received_ns)=? AND received_ns<?) ORDER BY seq LIMIT ?", (len(cutoff), len(cutoff), cutoff, self.limits.batch_rows)).fetchall()
                high = hot.execute("SELECT cursor FROM sentinel_state WHERE id=1").fetchone()[0]
                _validate_rows(rows, self.config["namespace"])
                if not rows:
                    return self.archive_status(now)
                if len(_canonical(rows).encode()) > self.limits.max_scan_bytes:
                    raise ArchiveUnavailable("archive batch bound exceeded")
                cold, _, _ = self._cold(hot)
                memory = self._memory(hot, cold, time.monotonic() + self.limits.query_seconds)
            try:
                cursors = [0, rows[0][0], rows[-1][0], high]
                expected = self._replay_digest(memory, cursors)
                with tempfile.TemporaryDirectory(prefix="archive-write-", dir=self.directory) as folder:
                    output = Path(folder) / "batch.parquet"
                    with _duck(self.limits, [output]) as engine:
                        engine.execute(f"CREATE TABLE batch({TYPES})")
                        engine.executemany(f"INSERT INTO batch VALUES({','.join('?' for _ in FIELDS)})", rows)
                        engine.execute("COPY (SELECT * FROM batch ORDER BY seq) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [str(output)])
                        back = engine.execute(f"SELECT {COLS} FROM read_parquet(?) ORDER BY seq", [str(output)]).fetchall()
                    if back != rows:
                        raise ArchiveUnavailable("archive export parity failure")
                    for row in rows:
                        memory.execute("DELETE FROM records WHERE seq=?", (row[0],))
                    memory.executemany(f"INSERT INTO records({COLS}) VALUES({','.join('?' for _ in FIELDS)})", back)
                    if self._replay_digest(memory, cursors) != expected:
                        raise ArchiveUnavailable("archive replay parity failure")
                    data = _read_file(output, self.limits.max_scan_bytes)
                    checksum = hashlib.sha256(data).hexdigest()
                    manifest = {"schema_version": VERSION, "format": "parquet-zstd", "project_id": self.config["project_id"],
                                "namespace": self.config["namespace"], "dataset_id": self.dataset_id, "generation": generation + 1,
                                "object": checksum + ".parquet", "sha256": checksum, "bytes": len(data), "rows": len(rows),
                                "first_seq": rows[0][0], "last_seq": rows[-1][0], "content_sha256": _digest(rows),
                                "received_min_ns": str(min(int(r[2]) for r in rows)), "received_max_ns": str(max(int(r[2]) for r in rows)),
                                "cutoff_ns": cutoff, "created_ns": str(now), "high_watermark": high,
                                "verification": "full_rows_and_replay", "duckdb_version": DUCKDB_VERSION}
                    _validate_manifest(manifest, self.config, self.dataset_id)
                    target = self.archive_dir / manifest["object"]
                    with output.open("rb") as handle:
                        os.fsync(handle.fileno())
                    _checkpoint("before_object_publication")
                    if target.exists():
                        if _hash_file(target, self.limits.max_scan_bytes) != checksum:
                            raise ArchiveUnavailable("archive object collision")
                    else:
                        os.link(output, target)
                    _fsync_dir(self.archive_dir)
                    sidecar = target.with_suffix(".manifest.json")
                    # A prior interrupted pre-catalog attempt can be resumed only
                    # for the same verified bytes and scope; no cold object is deleted.
                    if sidecar.exists():
                        prior = _json_file(sidecar)
                        if any(prior.get(key) != manifest[key] for key in MANIFEST_KEYS - {"created_ns", "cutoff_ns", "high_watermark"}) or type(prior.get('high_watermark')) is not int or prior['high_watermark']>high:
                            raise ArchiveUnavailable("archive manifest collision")
                        manifest = _validate_manifest(prior, self.config, self.dataset_id)
                    else:
                        _write_json(sidecar, manifest)
                    _checkpoint("after_object_publication")
                    with self._hot(write=True) as hot:
                        if hot.execute("SELECT generation FROM archive_meta WHERE id=1").fetchone() != (generation,):
                            raise ArchiveUnavailable("archive generation changed")
                        hot.execute("INSERT INTO archive_objects(generation,manifest) VALUES(?,?)", (generation + 1, _canonical(manifest)))
                        hot.execute("UPDATE archive_meta SET generation=?,last_clock_ns=? WHERE id=1", (generation + 1, str(now)))
                    _checkpoint("after_catalog_publication")
            finally:
                memory.close()
            self._evict_published()
            return self.archive_status(now)


def _source_signature(source, limits):
    result = {"main": _hash_file(source, limits.max_database_bytes)}
    wal = source.with_name(source.name + "-wal")
    if wal.exists() and wal.stat().st_size:
        result["wal"] = _hash_file(wal, limits.max_database_bytes)
    return result


def _migrate(source, destination, config, evidence_config=None, *, task_config=None, metric_details=False,
             recovery_config=None, recovery_interval=30, fleet_config=None, offline=False, limits=None, now_ns=None):
    """Copy and verify an explicitly stopped source into a NEW archive directory.

    Snapshot reads open the original SQLite file/WAL read-only. Interrupted staging belongs to
this operation and is resumable by the exact same invocation. Never overwrite an
existing destination or copy new source writes into an adopted archive store.
"""
    if offline is not True:
        raise ValueError("archive migration requires explicit offline custody")
    source, destination = _absolute(source), _absolute(destination)
    config = sentinel.validate_config(json.loads(_canonical(config)))
    limits = limits or Limits()
    if not source.is_file() or destination.exists() or not destination.parent.is_dir() or destination == source.parent:
        raise ValueError("archive migration requires a new destination")
    signature = _source_signature(source, limits)
    stage = destination.with_name("." + destination.name + ".archive-migration")
    identity = {"schema_version": VERSION, "source": str(source), "destination": str(destination),
                "source_files_sha256": signature, "config_digest": sentinel.digest(config),
                "evidence_config_digest": _digest(evidence_config), "task_config_digest": _digest(task_config),
                "metric_details": metric_details, "recovery_config_digest": _digest(recovery_config),
                "fleet_config_digest": _digest(fleet_config),
                "recovery_interval": recovery_interval}
    if stage.exists():
        if stage.is_symlink() or _json_file(stage / "migration.json") != identity:
            raise ArchiveUnavailable("migration staging ownership mismatch")
    else:
        stage.mkdir(mode=0o700)
        _write_json(stage / "migration.json", identity)
    with (stage / "migration.lock").open("a+b") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ArchiveUnavailable("migration already running") from None
        path = stage / "journal.sqlite3"
        initialized = stage / "initialized.json"
        if initialized.exists() and _json_file(initialized) != {"schema_version": VERSION, "initialized": True}:
            raise ArchiveUnavailable("migration initialization marker invalid")
        if not initialized.exists():
            for suffix in ("", "-wal", "-shm"):
                candidate = Path(str(path) + suffix)
                if candidate.exists():
                    candidate.unlink()
            with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
                with closing(sqlite3.connect(path)) as copied:
                    original.backup(copied)
            if _source_signature(source, limits) != signature:
                raise ArchiveUnavailable("source changed during offline migration")
            base = sentinel.Store(path, config, evidence_config, **_store_options(task_config, metric_details, recovery_config, recovery_interval, fleet_config))
            with base.db(write=True) as connection:
                connection.executescript("""
                    CREATE TABLE archive_meta(id INTEGER PRIMARY KEY CHECK(id=1),version TEXT NOT NULL,
                        project_id TEXT NOT NULL,namespace TEXT NOT NULL,dataset_id TEXT NOT NULL,
                        generation INTEGER NOT NULL,last_clock_ns TEXT);
                    CREATE TABLE archive_objects(generation INTEGER PRIMARY KEY,manifest TEXT NOT NULL);
                    CREATE TABLE archive_identities(identity TEXT PRIMARY KEY,seq INTEGER UNIQUE NOT NULL);
                    CREATE TRIGGER archive_dedupe BEFORE INSERT ON records
                        WHEN EXISTS(SELECT 1 FROM archive_identities WHERE identity=NEW.identity) BEGIN
                        UPDATE sqlite_sequence SET seq=seq+1 WHERE name='records';
                        SELECT RAISE(IGNORE);
                    END;
                    CREATE TRIGGER archive_config_guard BEFORE UPDATE OF value ON meta
                        WHEN OLD.key='config' AND NEW.value<>OLD.value BEGIN
                        SELECT RAISE(ABORT,'archive configuration requires an archive-aware migration');
                    END;
                """)
                # Legacy migration computes its boundary from MAX(hot seq).
                # Preserve old epochs, but prevent a later legacy transition from
                # silently applying new bindings inside an archived cursor range.
                for table in ("sentinel_config_epochs", "sentinel_config_operations"):
                    if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                        connection.execute("CREATE TRIGGER archive_guard_" + table + " BEFORE INSERT ON " + table + " BEGIN SELECT RAISE(ABORT,'archive configuration requires an archive-aware migration'); END")
                connection.execute("INSERT INTO archive_meta VALUES(1,?,?,?,?,0,NULL)", (VERSION, config["project_id"], config["namespace"], str(uuid.uuid4())))
                connection.execute("UPDATE sentinel_state SET version=? WHERE id=1", (PROJECTION_VERSION,))
            (stage / "archives").mkdir(mode=0o700, exist_ok=True)
            _write_json(stage / "initialized.json", {"schema_version": VERSION, "initialized": True})
        store = ArchiveStore(stage, config, evidence_config, task_config=task_config, metric_details=metric_details,
                             recovery_config=recovery_config, recovery_interval=recovery_interval, fleet_config=fleet_config, limits=limits)
        store.archive_once(now_ns)
        # Validate complete logical history and representative replay in the new
        # destination before its publication, with the source still unchanged.
        with store.db() as reconstructed:
            if reconstructed.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ArchiveUnavailable("migrated journal integrity failure")
            if reconstructed.execute("SELECT COUNT(*) FROM records").fetchone()[0] != reconstructed.execute("SELECT record_count FROM sentinel_state WHERE id=1").fetchone()[0]:
                raise ArchiveUnavailable("migrated journal count mismatch")
        if _source_signature(source, limits) != signature:
            raise ArchiveUnavailable("source changed during offline migration")
        with store._hot(write=True) as connection:
            pass
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        with path.open("rb") as handle:
            os.fsync(handle.fileno())
        _checkpoint("before_destination_publication")
        if destination.exists():
            raise ArchiveUnavailable("migration destination appeared")
        _publish_directory(stage, destination)
        _fsync_dir(destination.parent)
    return ArchiveStore(destination, config, evidence_config, task_config=task_config, metric_details=metric_details,
                        recovery_config=recovery_config, recovery_interval=recovery_interval, fleet_config=fleet_config, limits=limits)


def migrate(source, destination, config, evidence_config=None, *, task_config=None, metric_details=False,
            recovery_config=None, recovery_interval=30, fleet_config=None, offline=False, limits=None, now_ns=None):
    """Explicit offline copy with a source writer lock; no source data changes.

The lock is additional race protection, not proof that the operator stopped the
source service. Backup reads use a second read-only connection while this empty
transaction prevents concurrent commits. Nothing is committed to the source.
    """
    if offline is not True:
        raise ValueError("archive migration requires explicit offline custody")
    source = _absolute(source)
    if not source.is_file():
        raise ValueError("archive source unavailable")
    with closing(sqlite3.connect(source.as_uri() + "?mode=rw", uri=True, timeout=5)) as guard:
        try:
            guard.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as error:
            raise ArchiveUnavailable("source writer unavailable for offline migration") from error
        try:
            return _migrate(source, destination, config, evidence_config, task_config=task_config,
                            metric_details=metric_details, recovery_config=recovery_config, recovery_interval=recovery_interval, fleet_config=fleet_config,
                            offline=offline, limits=limits, now_ns=now_ns)
        finally:
            guard.rollback()
