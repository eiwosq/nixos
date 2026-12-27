"""Regression tests for Office preview, cache lifecycle and Yazi openers."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("XDG_RUNTIME_DIR", tempfile.gettempdir())
spec = importlib.util.spec_from_file_location("document_viewer", ROOT / "scripts/documents/viewer.py")
viewer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(viewer)


class DocumentViewerCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.cache = root / "cache"
        self.leases = root / "runtime" / "leases"
        self.cache.mkdir()
        self.leases.mkdir(parents=True)
        self.old_cache, self.old_leases = viewer.CACHE, viewer.LEASES
        viewer.CACHE, viewer.LEASES = self.cache, self.leases

    def tearDown(self):
        viewer.CACHE, viewer.LEASES = self.old_cache, self.old_leases
        self.temp.cleanup()

    def pdf(self, name="preview.pdf", data=b"%PDF-1.7\ncontent"):
        path = self.cache / name
        path.write_bytes(data)
        return path

    def test_expired_cache_entry_is_removed(self):
        path = self.pdf()
        old = time.time() - viewer.AGE - 10
        os.utime(path, (old, old))
        self.assertTrue(viewer.prune())
        self.assertFalse(path.exists())

    def test_recent_launch_marker_protects_until_grace_expires(self):
        path = self.pdf()
        marker = self.leases / path.name
        marker.touch()
        now = time.time()
        os.utime(marker, (now, now))
        self.assertTrue(viewer.launch_pending(path, now))
        self.assertFalse(viewer.launch_pending(path, now + viewer.LAUNCH_GRACE + 1))
        self.assertFalse(marker.exists())

    def test_open_document_is_preserved_when_clearing_cache(self):
        path = self.pdf()
        with patch.object(viewer, "in_use", return_value=True):
            self.assertTrue(viewer.prune(clear=True))
        self.assertTrue(path.exists())

    def test_expired_launch_marker_is_removed_even_for_a_young_pdf(self):
        path = self.pdf()
        marker = self.leases / path.name
        marker.touch()
        old = time.time() - viewer.LAUNCH_GRACE - 10
        os.utime(marker, (old, old))
        with patch.object(viewer, "in_use", return_value=False):
            self.assertTrue(viewer.prune())
        self.assertTrue(path.exists())
        self.assertFalse(marker.exists())

    def test_fuser_errors_fail_closed(self):
        path = self.pdf()
        with patch.object(viewer.subprocess, "run", return_value=Mock(returncode=2)) as run:
            self.assertTrue(viewer.in_use(path))
        self.assertEqual(run.call_args.args[0][:2], ["fuser", "-s"])

    def test_fuser_detects_a_file_open_in_the_current_process(self):
        path = self.pdf()
        with path.open("rb"):
            self.assertTrue(viewer.in_use(path))

    def test_fuser_no_process_allows_pruning(self):
        path = self.pdf()
        with patch.object(viewer.subprocess, "run", return_value=Mock(returncode=1)):
            self.assertFalse(viewer.in_use(path))
            self.assertTrue(viewer.prune(clear=True))
        self.assertFalse(path.exists())

    def test_cache_limit_does_not_delete_open_file(self):
        path = self.pdf(data=b"x" * 8)
        with patch.object(viewer, "in_use", return_value=True):
            self.assertFalse(viewer.prune(required=viewer.LIMIT))
        self.assertTrue(path.exists())

    def test_conversion_creates_pdf_and_short_lived_launch_marker(self):
        source = Path(self.temp.name) / "source.docx"
        source.write_bytes(b"office document")

        def fake_convert(args, **kwargs):
            outdir = Path(args[args.index("--outdir") + 1])
            (outdir / "input.pdf").write_bytes(b"%PDF-1.7\nconverted")
            return Mock(returncode=0)

        with patch.object(viewer.shutil, "which", return_value="/usr/bin/libreoffice"), \
             patch.object(viewer.subprocess, "run", side_effect=fake_convert):
            result = viewer.convert(source)
        self.assertTrue(viewer.valid_pdf(result))
        self.assertTrue((self.leases / result.name).exists())

    def test_conversion_reuses_content_addressed_pdf(self):
        source = Path(self.temp.name) / "source.docx"
        source.write_bytes(b"office document")

        def fake_convert(args, **kwargs):
            outdir = Path(args[args.index("--outdir") + 1])
            (outdir / "input.pdf").write_bytes(b"%PDF-1.7\nconverted")
            return Mock(returncode=0)

        with patch.object(viewer.shutil, "which", return_value="/usr/bin/libreoffice"), \
             patch.object(viewer.subprocess, "run", side_effect=fake_convert) as run:
            first = viewer.convert(source)
            run.reset_mock()
            second = viewer.convert(source)
            run.assert_not_called()
        self.assertEqual(first, second)

    def test_conversion_rejects_invalid_converter_output(self):
        source = Path(self.temp.name) / "source.docx"
        source.write_bytes(b"office document")

        def fake_convert(args, **kwargs):
            outdir = Path(args[args.index("--outdir") + 1])
            (outdir / "input.pdf").write_bytes(b"not a pdf")
            return Mock(returncode=0)

        with patch.object(viewer.shutil, "which", return_value="/usr/bin/libreoffice"), \
             patch.object(viewer.subprocess, "run", side_effect=fake_convert):
            with self.assertRaisesRegex(RuntimeError, "did not produce a PDF"):
                viewer.convert(source)

    def test_office_conversion_failure_falls_back_to_libreoffice(self):
        source = Path(self.temp.name) / "source.docx"
        source.write_bytes(b"office document")
        with patch.object(viewer.sys, "argv", ["document-viewer", str(source)]), \
             patch.object(viewer, "convert", side_effect=RuntimeError("conversion failed")), \
             patch.object(viewer, "notify"), \
             patch.object(viewer.subprocess, "Popen") as popen:
            viewer.main()
        popen.assert_called_once_with(["libreoffice", "--view", str(source)], close_fds=True)


class YaziDocumentOpenerTests(unittest.TestCase):
    def test_office_rule_offers_document_viewer_and_libreoffice(self):
        yazi = (ROOT / "home/yazi.nix").read_text(encoding="utf-8")
        self.assertIn('office = [{', yazi)
        self.assertIn("libreoffice --view", yazi)
        self.assertIn('use = [ "document" "office" ];', yazi)
        self.assertIn('mime = "application/vnd.openxmlformats-officedocument.', yazi)


if __name__ == "__main__":
    unittest.main()
