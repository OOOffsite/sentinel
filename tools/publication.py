"""Explicit public-site inputs and bounded publication checks (stdlib only)."""
from pathlib import Path, PurePosixPath
import json
import hashlib
import re

GROUPS = {"documents", "assets", "contracts", "examples", "references", "resources"}
TEXT = {".md", ".html", ".css", ".js", ".json", ".ts", ".svg", ".puml", ".toml", ".txt", ".patch"}
PRIVATE = re.compile(r"(?<![\w:/])/(?:Users|Volumes|home)/[^\s<>'\"]+|(?<![\w:/])/root/[a-zA-Z_]", re.IGNORECASE)
# Fingerprints avoid publishing the consumer-name inventory in the checker itself.
# This regression guard complements review; it is not a general secret detector.
DENIED_PHRASES = frozenset({
    '89b3d4f59392d466b8ab11e2d55faf92b9cbb1c2136789e9030db7954c7b4b7d',
    '738b49839b34bc80c44ff7c89cc28561c8a788d9cf85a412fb75ed8bc52356a5',
    '6311282fd546dc23c5a8d38fa5446c3bd678ee190aa087450f4230429417651a',
    'e2b49dbbe3c0d8971e54924808e3ca2e1eaaabd24eee47c78eb609f92d109cf0',
    '0e06942e388cf554035384a07bf5c780988d9bd993a059856681d046cddb5484',
    '22c4ef3df595d867bf0cc87d0cffab1cdc6e6e3e8426d9eb35e483d4938f4069',
    'ac2836d20139cb0d40d6050d500a21fd7ed38098d0a46ed867f19606d2243ae2',
    '6fc87ecf7dc48bbe65531cc50e8d1a8017bb6b351edf0cee73542b360922e221',
    '7c82602500857aa6ed0cf38c4c3e4ec645bdcaa82c00b9155eb08be100c778a9',
})


def validate_text(path: str, text: str) -> None:
    # Preserved, public compatibility identifiers are not consumer inventories.
    text = re.sub(r"urn:atlas:[a-zA-Z0-9:._-]+|atlas\.[a-zA-Z0-9._-]+", "legacy-wire-id", text)
    words = re.findall(r"[a-z][a-z0-9_-]*", text.lower())
    denied = any(hashlib.sha256(" ".join(words[i:i+size]).encode()).hexdigest() in DENIED_PHRASES
                 for size in (1, 2) for i in range(len(words) - size + 1))
    if PRIVATE.search(text) or denied:
        raise ValueError(f"Private development context in public input: {path}")


def load(root: Path) -> dict[str, list[Path]]:
    value = json.loads((root / "site/publication.json").read_text())
    if type(value) is not dict or set(value) != GROUPS | {"schema"} or value["schema"] != "sentinel.publication/1":
        raise ValueError("Invalid public publication manifest")
    result, seen = {}, set()
    for group in sorted(GROUPS):
        entries = value[group]
        if type(entries) is not list:
            raise ValueError("Publication entries must be explicit lists")
        result[group] = []
        for entry in entries:
            if type(entry) is not str:
                raise ValueError("Invalid public input path")
            relative = PurePosixPath(entry)
            if relative.is_absolute() or ".." in relative.parts or str(relative) != entry or entry in seen:
                raise ValueError("Invalid or duplicate public input path")
            seen.add(entry)
            path = root / entry
            if not path.is_file() or any(p.is_symlink() for p in (path, *path.parents) if p != root.parent):
                raise ValueError(f"Missing or symlinked public input: {entry}")
            if group == "documents" and (relative.parts[0] != "docs" or path.suffix != ".md"):
                raise ValueError("Public documents must be Markdown under docs")
            if path.suffix in TEXT or path.name in {"LICENSE", "NOTICE"}:
                validate_text(entry, path.read_text())
            result[group].append(path)
    return result
