"""Explicit durable recovery observations; no source discovery or service controls.

The unchanged one-shot parser remains the source authority. This journal adds
cross-read continuity checks and replays its receipts without refreshing them.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import threading
import time

try:
    from . import recovery_evidence as source
except ImportError:
    import recovery_evidence as source

SNAPSHOT_SCHEMA = "sentinel.recovery-snapshot/1"
HISTORY_SCHEMA = "sentinel.recovery-history/1"
MAX_BYTES = 384 * 1024
MAX_REVISION = 9007199254740991
CONTINUITY = {"baseline", "continuous", "manager_changed", "source_unavailable",
              "source_changed_during_collection", "receipt_file_rotated", "receipt_file_truncated",
              "manager_sequence_regressed", "manager_incarnation_reentered", "receipt_identity_conflict",
              "sequence_identity_conflict", "receipt_sequence_regressed", "receipt_disappeared",
              "receipt_clock_regressed", "clock_regression", "future_clock"}
ACCEPTED = {"baseline", "continuous", "manager_changed"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _clock(value):
    if type(value) is not int or not 0 <= value <= 18446744073709551615:
        raise ValueError("invalid recovery clock")
    return value


def _count(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid recovery bound")


class RecoveryStore:
    """Independent revisions, explicitly bound to the legacy source config.

    Construction and read methods never collect. Only collect_once reads the
    two configured source files, outside the database transaction.
    """
    def __init__(self, path, source_config, *, namespace, interval_seconds=30, now_ns=time.time_ns):
        self.source_config = source.validate_config(source_config)
        if type(namespace) is not str or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", namespace):
            raise ValueError("invalid recovery namespace")
        _count(interval_seconds, 5, 600)
        self.path = Path(path)
        if self.path.resolve() in {Path(self.source_config[k]).resolve() for k in ("state_path", "receipts_path")}:
            raise ValueError("recovery journal must be separate from source files")
        self.namespace = namespace
        self.project_id = self.source_config["project_id"]
        self.interval_seconds = interval_seconds
        self.now_ns = now_ns
        self._collection_lock = threading.Lock()
        # Source paths remain in process configuration; only their binding hash
        # is retained. Poll cadence does not change evidence identity or TTL.
        self.scope_revision = digest({"source": self.source_config, "namespace": namespace})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db(write=True) as c:
            c.execute("CREATE TABLE IF NOT EXISTS recovery_meta (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, binding TEXT NOT NULL)")
            bound = c.execute("SELECT version,binding FROM recovery_meta WHERE id=1").fetchone()
            if bound and bound != (1, self.scope_revision):
                raise ValueError("recovery scope changed: use a new explicitly bound journal")
            c.execute("INSERT OR IGNORE INTO recovery_meta VALUES(1,1,?)", (self.scope_revision,))
            c.execute("CREATE TABLE IF NOT EXISTS recovery_samples (revision INTEGER PRIMARY KEY AUTOINCREMENT, received_ns TEXT NOT NULL, continuity TEXT NOT NULL, source_reason TEXT, payload TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS recovery_head (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS recovery_incarnations (incarnation TEXT PRIMARY KEY)")
            c.execute("CREATE TABLE IF NOT EXISTS recovery_receipts (receipt_id TEXT PRIMARY KEY, incarnation TEXT NOT NULL, sequence INTEGER NOT NULL, identity TEXT NOT NULL, UNIQUE(incarnation,sequence))")

    @contextmanager
    def db(self, *, write=False):
        c = sqlite3.connect(self.path, timeout=2)
        c.execute("PRAGMA busy_timeout=2000")
        try:
            with c:
                if write:
                    c.execute("BEGIN IMMEDIATE")
                yield c
        finally:
            c.close()

    def _read_once(self, received):
        cfg = self.source_config
        before_state, _, state_signature = source._read(cfg["state_path"], source.MAX_STATE_BYTES)
        before, prefix, receipt_signature = source._read(cfg["receipts_path"], source.MAX_TAIL_BYTES, tail=True)
        payload = source.collect(cfg, now_ns=received)
        if payload["status"] != "observed":
            return payload, None, []
        after, _, after_signature = source._read(cfg["receipts_path"], source.MAX_TAIL_BYTES, tail=True)
        after_state, _, after_state_signature = source._read(cfg["state_path"], source.MAX_STATE_BYTES)
        if (receipt_signature != after_signature or before != after or state_signature != after_state_signature or before_state != after_state):
            return payload, "source_changed_during_collection", []
        # Remember identities for every scoped receipt in the bounded window,
        # not merely each service's latest projected receipt. Private content is
        # hashed here, never retained or returned.
        services = {s["service_id"] for s in cfg["services"]}
        lines, _ = source._lines(before, prefix)
        identities = {}
        for line in lines:
            row = source._receipt(source._json(line))
            if row["projectId"] == self.project_id and row["serviceId"] in services:
                identities[row["receiptId"]] = (row["receiptId"], row["source"]["incarnation"], row["source"]["sequence"], digest(row))
        return payload, {"device": receipt_signature[0], "inode": receipt_signature[1], "size": receipt_signature[2]}, list(identities.values())

    def collect_once(self):
        """Persist one bounded attempt; failures withdraw current evidence."""
        with self._collection_lock:
            received = _clock(self.now_ns())
            payload = None
            witness = None
            identities = []
            source_reason = None
            try:
                payload, witness, identities = self._read_once(received)
                source_reason = payload["reason"]
            except source.RecoveryEvidenceError as error:
                source_reason = str(error)
            except Exception:
                source_reason = "source_unavailable"
            with self.db(write=True) as c:
                row = c.execute("SELECT value FROM recovery_head WHERE id=1").fetchone()
                head = json.loads(row[0]) if row else None
                continuity = self._qualify(c, payload, witness, identities, head, received)
                if continuity in ACCEPTED:
                    receipts = {s["service_id"]: {k: s["receipt"][k] for k in ("receipt_id", "manager_incarnation", "sequence", "observed_at_ns")}
                                for s in payload["services"] if s["receipt"] is not None}
                    head = {"manager": payload["manager"], "file": witness, "received_ns": str(received), "services": receipts}
                    c.execute("INSERT OR REPLACE INTO recovery_head VALUES(1,?)", (canonical(head),))
                    c.execute("INSERT OR IGNORE INTO recovery_incarnations VALUES(?)", (payload["manager"]["incarnation"],))
                    c.executemany("INSERT OR IGNORE INTO recovery_incarnations VALUES(?)", ((r[1],) for r in identities))
                    c.executemany("INSERT OR IGNORE INTO recovery_receipts VALUES(?,?,?,?)", identities)
                else:
                    # Historical samples retain the explicit failure, never
                    # revive a previous payload or expose rejected receipt rows.
                    payload = None
                raw = canonical(payload) if payload is not None else None
                if raw is not None and len(raw.encode()) > MAX_BYTES:
                    raise ValueError("recovery sample too large")
                c.execute("INSERT INTO recovery_samples(received_ns,continuity,source_reason,payload) VALUES(?,?,?,?)",
                          (str(received), continuity, source_reason, raw))
                return c.execute("SELECT last_insert_rowid()").fetchone()[0]

    def _qualify(self, c, payload, witness, identities, head, received):
        if payload is None or payload["status"] != "observed":
            return "source_unavailable"
        if type(witness) is str:
            return witness
        if not isinstance(witness, dict):
            return "source_unavailable"
        manager = payload["manager"]
        receipts = {s["service_id"]: s["receipt"] for s in payload["services"]}
        if any(r and int(r["observed_at_ns"]) > received for r in receipts.values()):
            return "future_clock"
        if head:
            if received < int(head["received_ns"]):
                return "clock_regression"
            if (witness["device"], witness["inode"]) != (head["file"]["device"], head["file"]["inode"]):
                return "receipt_file_rotated"
            if witness["size"] < head["file"]["size"]:
                return "receipt_file_truncated"
            if manager["state_sequence"] < head["manager"]["state_sequence"]:
                return "manager_sequence_regressed"
            if manager["incarnation"] != head["manager"]["incarnation"] and c.execute("SELECT 1 FROM recovery_incarnations WHERE incarnation=?", (manager["incarnation"],)).fetchone():
                return "manager_incarnation_reentered"
            for sid, old in head["services"].items():
                row = receipts.get(sid)
                if row is None:
                    return "receipt_disappeared"
                if row["sequence"] < old["sequence"]:
                    return "receipt_sequence_regressed"
                if int(row["observed_at_ns"]) < int(old["observed_at_ns"]):
                    return "receipt_clock_regressed"
        for identity in identities:
            old = c.execute("SELECT incarnation,sequence,identity FROM recovery_receipts WHERE receipt_id=?", (identity[0],)).fetchone()
            if old and old != identity[1:]:
                return "receipt_identity_conflict"
            old = c.execute("SELECT receipt_id FROM recovery_receipts WHERE incarnation=? AND sequence=?", identity[1:3]).fetchone()
            if old and old[0] != identity[0]:
                return "sequence_identity_conflict"
        if not head:
            return "baseline"
        return "continuous" if manager["incarnation"] == head["manager"]["incarnation"] else "manager_changed"

    def counters(self):
        with self.db() as c:
            revision = c.execute("SELECT COALESCE(MAX(revision),0) FROM recovery_samples").fetchone()[0]
        return {"recovery_revision": revision, "scope_revision": self.scope_revision}

    def _view(self, row, at):
        result = {"schema_version": SNAPSHOT_SCHEMA, "project_id": self.project_id, "namespace": self.namespace,
                  "scope_revision": self.scope_revision, "revision": 0, "received_ns": None,
                  "qualified_at_ns": str(at), "continuity": None, "source_reason": None, "state": "waiting", "payload": None}
        if row is None:
            return result
        revision, received, continuity, reason, raw = row
        payload = json.loads(raw) if raw else None
        result.update(revision=revision, received_ns=received, continuity=continuity, source_reason=reason, state="unavailable", payload=payload)
        if payload is None:
            return result
        receipts = [s["receipt"] for s in payload["services"] if s["receipt"] is not None]
        for receipt in receipts:
            age = at - int(receipt["observed_at_ns"])
            receipt["age_ns"] = str(age) if age >= 0 else None
            receipt["freshness"] = "future" if age < 0 else "stale" if age > self.source_config["ttl_seconds"] * 10**9 else "fresh"
        if at < int(received) or any(r["freshness"] == "future" for r in receipts):
            result["state"] = "unknown"
        elif not receipts:
            result["state"] = "unknown"
        elif any(r["freshness"] == "stale" for r in receipts):
            result["state"] = "stale"
        elif continuity == "manager_changed" or payload["coverage"]["partial"] or len(receipts) != len(payload["services"]) or any(r["reconciliation"] != "same_watermark" for r in receipts):
            result["state"] = "partial"
        else:
            result["state"] = "available"
        return result

    def snapshot(self, revision=None):
        if revision is not None:
            _count(revision, 0, MAX_REVISION)
        with self.db() as c:
            row = c.execute("SELECT revision,received_ns,continuity,source_reason,payload FROM recovery_samples " +
                            ("WHERE revision<=? " if revision is not None else "") + "ORDER BY revision DESC LIMIT 1",
                            (revision,) if revision is not None else ()).fetchone()
        at = int(row[1]) if row and revision is not None else _clock(self.now_ns())
        return self._view(row, at)

    def history(self, after=0, limit=100):
        _count(after, 0, MAX_REVISION)
        _count(limit, 1, 100)
        with self.db() as c:
            found = c.execute("SELECT revision,received_ns,continuity,source_reason,payload FROM recovery_samples WHERE revision>? ORDER BY revision LIMIT ?", (after, limit+1)).fetchall()
        rows, used = [], 0
        for row in found[:limit]:
            view = self._view(row, int(row[1]))
            size = len(canonical(view).encode())
            if rows and used + size > MAX_BYTES:
                break
            rows.append(view)
            used += size
        return {"schema_version": HISTORY_SCHEMA, "project_id": self.project_id, "namespace": self.namespace,
                "scope_revision": self.scope_revision, "rows": rows,
                "next_after": rows[-1]["revision"] if rows else after, "has_more": len(found) > len(rows)}
