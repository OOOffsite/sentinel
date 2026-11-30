"""Public inputs cannot silently expand to include internal branch documents."""
import json
import hashlib
from unittest.mock import patch
from pathlib import Path, PurePosixPath
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import publication


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "site").mkdir()
        (self.root / "docs").mkdir()
        (self.root / "docs/public.md").write_text("# Public guide\n")
        self.manifest = {"schema": "sentinel.publication/1", **{key: [] for key in publication.GROUPS}}
        self.manifest["documents"] = ["docs/public.md"]

    def tearDown(self):
        self.tmp.cleanup()

    def load(self):
        (self.root / "site/publication.json").write_text(json.dumps(self.manifest))
        return publication.load(self.root)

    def test_unlisted_private_notes_are_not_selected(self):
        # Construct synthetic paths so the sdist itself stays free of workstation
        # path literals while exercising the exact publication guard strings.
        (self.root / "docs/internal.md").write_text(str(PurePosixPath('/', 'Users', 'operator', 'private-project')))
        self.assertEqual(self.load()["documents"], [self.root / "docs/public.md"])

    def test_listed_private_context_fails_closed(self):
        paths = [('Users', 'operator', 'project'), ('Volumes', 'disk', 'project'),
                 ('home', 'operator', 'project'), ('root', 'worker')]
        for value in (str(PurePosixPath('/', *parts)) for parts in paths):
            with self.subTest(value=value):
                (self.root / "docs/public.md").write_text(value)
                with self.assertRaisesRegex(ValueError, "Private development context"):
                    self.load()

    def test_duplicate_traversal_missing_and_absolute_paths_fail(self):
        for values in (["docs/public.md"] * 2, ["../private.md"], ["/private.md"], ["docs/missing.md"]):
            self.manifest["documents"] = values
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.load()

    def test_symlinked_inputs_fail(self):
        (self.root / "docs/alias.md").symlink_to(self.root / "docs/public.md")
        self.manifest["documents"] = ["docs/alias.md"]
        with self.assertRaisesRegex(ValueError, "symlinked"):
            self.load()

    def test_preserved_wire_identifiers_are_not_rebranded(self):
        publication.validate_text("contract.json", '"atlas.agent.state.v1" "urn:atlas:simulator" "atlas_sentinel"')
        fingerprint = hashlib.sha256(b"private project").hexdigest()
        with patch.object(publication, "DENIED_PHRASES", {fingerprint}), self.assertRaises(ValueError):
            publication.validate_text("guide.md", "Actual private project inventory")

    def test_manifest_shape_is_strict(self):
        self.manifest["include_everything"] = True
        with self.assertRaisesRegex(ValueError, "Invalid public publication manifest"):
            self.load()


if __name__ == "__main__":
    unittest.main()
