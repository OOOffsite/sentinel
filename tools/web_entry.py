"""One explicit project-owned HTML entry; all other routes stay packaged."""
from dataclasses import dataclass
import hashlib
from html import escape
import os
from pathlib import Path
import stat

MAX_ENTRY_BYTES = 256 * 1024
# Inert in the source and in default responses. The server activates this exact
# hook only with --unh-overlay; the implementation stays in the installed wheel.
OVERLAY_SLOT = b'<template id="sentinel-unh-overlay">\n<script type="module" src="./assets/unh-overlay.js"></script>\n</template>'


@dataclass(frozen=True)
class LiveEntry:
    path: Path
    source: str
    body: bytes

    @property
    def sha256(self):
        return hashlib.sha256(self.body).hexdigest()

    def render(self, project_id, overlay=False):
        if not overlay:
            return self.body
        marker = ('<script type="module" src="./assets/unh-overlay.js" '
                  'data-sentinel-unh data-project="' + escape(project_id, quote=True) +
                  '"></script>').encode()
        if self.source == 'project':
            return self.body.replace(OVERLAY_SLOT, marker)
        return self.body.replace(b'</body>', marker + b'\n</body>')


def load_entry(packaged_path, project_path=None):
    """Read once before listening, bounding bytes and rejecting special files."""
    path = Path(project_path) if project_path is not None else Path(packaged_path)
    if path.suffix.lower() != '.html':
        raise ValueError('web entry must be an .html file')
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError('web entry must be a regular file, not a symlink or special file')
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('web entry must be a regular file')
        body = stream.read(MAX_ENTRY_BYTES + 1)
    if len(body) > MAX_ENTRY_BYTES:
        raise ValueError('web entry exceeds the 256 KiB limit')
    body.decode('utf-8')
    if body.count(b'</body>') != 1:
        raise ValueError('web entry requires exactly one </body> closing tag')
    if project_path is not None and body.count(OVERLAY_SLOT) != 1:
        raise ValueError('project web entry requires the single unchanged overlay template from materialize-entry')
    return LiveEntry(path.resolve(), 'project' if project_path is not None else 'package', body)


def materialize_entry(packaged_path, output):
    """Create a consumer-owned entry without assets, manifests or runtime work."""
    output = Path(output)
    if output.suffix.lower() != '.html':
        raise ValueError('output must be an .html file')
    template = load_entry(packaged_path)
    if OVERLAY_SLOT in template.body:
        raise ValueError('packaged entry already contains a project overlay template')
    body = template.body.replace(b'</body>', OVERLAY_SLOT + b'\n</body>')
    if len(body) > MAX_ENTRY_BYTES:
        raise ValueError('materialized web entry exceeds the 256 KiB limit')
    # The caller chooses an existing parent directory. Never overwrite even an
    # empty file or a dangling symlink, and never create a second asset tree.
    with output.open('xb') as stream:
        stream.write(body)
    return {'path': str(output.resolve()), 'entry_sha256': hashlib.sha256(body).hexdigest(),
            'template_sha256': template.sha256, 'bytes': len(body),
            'runtime_started': False, 'overlay_enabled': False}
