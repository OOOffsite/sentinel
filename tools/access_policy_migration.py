"""Explicit offline /1→/2 issuer migration. No discovery, network, or TOFU."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat

try:
    from . import access_policy as access
except ImportError:
    import access_policy as access

PROVENANCE_VERSION = "sentinel.access-policy-issuer-provenance/1"
RECEIPT_VERSION = "sentinel.access-policy-migration-receipt/1"


def migration_document(source_raw, provenance_raw):
    """Transform only when prior issuer evidence names this exact legacy input."""
    try:
        if len(source_raw) > access.MAX_POLICY or len(provenance_raw) > access.MAX_POLICY:
            raise ValueError()
        source = access.validate_legacy(json.loads(source_raw, object_pairs_hook=access.strict_object))
        provenance = json.loads(provenance_raw, object_pairs_hook=access.strict_object)
        if (not isinstance(provenance, dict) or set(provenance) != {
                "schema_version", "legacy_policy_sha256", "approval_reference", "provider_issuers"}
                or provenance["schema_version"] != PROVENANCE_VERSION):
            raise ValueError()
        source_hash = hashlib.sha256(source_raw).hexdigest()
        if provenance["legacy_policy_sha256"] != source_hash:
            raise ValueError()
        reference = access.text(provenance["approval_reference"], 512)
        if (len(reference) < 12 or reference != reference.strip()
                or not any(c.isalpha() for c in reference) or not any(c.isdigit() for c in reference)
                or reference.casefold() in {"replace-with-reference", "approval-reference", "not-available"}):
            raise ValueError()
        bindings = access.issuer_bindings(provenance["provider_issuers"])
        if set(bindings) != {user["provider"] for user in source["users"]}:
            raise ValueError()
        migrated = access.validate(dict(source, schema_version=access.VERSION,
                                       revision=source["revision"] + 1, provider_issuers=bindings))
        output = (access.canonical(migrated) + "\n").encode()
        if len(output) > access.MAX_POLICY:
            raise ValueError()
        receipt = {
            "schema_version": RECEIPT_VERSION,
            "legacy_policy_sha256": source_hash,
            "issuer_provenance_sha256": hashlib.sha256(provenance_raw).hexdigest(),
            "policy_sha256": hashlib.sha256(output).hexdigest(),
            "approval_reference": reference,
            "source_schema_version": access.LEGACY_VERSION,
            "destination_schema_version": access.VERSION,
            "source_revision": source["revision"],
            "destination_revision": migrated["revision"],
            "provider_issuers": bindings,
        }
        return output, receipt
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise ValueError("migration requires a valid legacy policy and exact prior approved issuer provenance") from None


def _destination(path):
    path = Path(path)
    if (not path.is_absolute() or path.name in {"", ".", ".."}
            or any(p.is_symlink() for p in (path, *path.parents)) or os.path.lexists(path)):
        raise ValueError("migration destinations must be new absolute nonsymlink paths")
    directory = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    info = os.fstat(directory)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        os.close(directory)
        raise ValueError("migration output directory must be owned and not writable by others")
    return path, directory


def migrate(source, provenance, destination, receipt_path):
    """Create two owner-only files without modifying or overwriting any input.

    A process crash can leave only the policy published. Ordinary failures roll
    back only newly linked files whose inode still matches our staged output.
    """
    source_raw = access.private_read(source)
    provenance_raw = access.private_read(provenance)
    output, receipt = migration_document(source_raw, provenance_raw)
    if Path(destination) == Path(receipt_path):
        raise ValueError("policy and receipt destinations must differ")
    targets, staged, published = [], [], []
    try:
        targets.append(_destination(destination))
        targets.append(_destination(receipt_path))
        bodies = [output, (access.canonical(receipt) + "\n").encode()]
        for (path, directory), body in zip(targets, bodies):
            # Private stages in the held destination directory; O_EXCL prevents
            # overwrite even when another process creates the requested name.
            name = ".policy-migration-" + os.urandom(16).hex()
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
            staged.append((directory, name))
            with os.fdopen(fd, "wb") as stream:
                stream.write(body); stream.flush(); os.fsync(stream.fileno())
        for (path, directory), (_, name) in zip(targets, staged):
            os.link(name, path.name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
            published.append((directory, path.name, os.stat(name, dir_fd=directory)))
            os.fsync(directory)
        return receipt
    except BaseException:
        for directory, name, original in reversed(published):
            try:
                current = os.stat(name, dir_fd=directory, follow_symlinks=False)
                if (current.st_dev, current.st_ino) == (original.st_dev, original.st_ino):
                    os.unlink(name, dir_fd=directory)
                    os.fsync(directory)
            except OSError:
                pass
        raise
    finally:
        for directory, name in staged:
            try:
                os.unlink(name, dir_fd=directory)
            except FileNotFoundError:
                pass
        for _, directory in targets:
            os.close(directory)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("source", "provenance", "destination", "receipt"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        receipt = migrate(args.source, args.provenance, args.destination, args.receipt)
    except (OSError, ValueError, RecursionError):
        parser.exit(1, "migration refused: invalid provenance, unsafe paths, or unavailable new destinations\n")
    print("Migration prepared; source unchanged. Review the new policy and receipt before adoption.")
    print("legacy_policy_sha256=" + receipt["legacy_policy_sha256"])
    print("policy_sha256=" + receipt["policy_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
