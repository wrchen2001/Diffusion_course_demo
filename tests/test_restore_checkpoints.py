import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.restore_checkpoints import main, restore_checkpoint, verify_checkpoint


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


class RestoreCheckpointsTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.source_root = self.root / "source"
        self.destination_root = self.root / "destination"
        self.source_root.mkdir()
        self.destination_root.mkdir()

    def tearDown(self):
        self.temporary_directory.cleanup()

    def make_checkpoint(self, path="outputs/demo.pt"):
        chunks = [b"first checkpoint chunk\n", b"second checkpoint chunk\n"]
        part_paths = []
        for index, chunk in enumerate(chunks):
            part_path = Path("chunks") / "demo.pt.part-{:03d}".format(index)
            absolute_part_path = self.source_root / part_path
            absolute_part_path.parent.mkdir(parents=True, exist_ok=True)
            absolute_part_path.write_bytes(chunk)
            part_paths.append(
                {
                    "path": part_path.as_posix(),
                    "size_bytes": len(chunk),
                    "sha256": sha256_bytes(chunk),
                }
            )

        payload = b"".join(chunks)
        return {
            "path": path,
            "size_bytes": len(payload),
            "sha256": sha256_bytes(payload),
            "parts": part_paths,
        }, payload

    def test_restore_reassembles_valid_parts(self):
        checkpoint, payload = self.make_checkpoint()

        verify_checkpoint(self.source_root, checkpoint)
        restored_path = restore_checkpoint(
            self.source_root, self.destination_root, checkpoint
        )

        self.assertTrue(
            restored_path.samefile(
                self.destination_root / "outputs" / "demo.pt"
            )
        )
        self.assertEqual(restored_path.read_bytes(), payload)

    def test_restore_rejects_corrupt_part_without_destination(self):
        checkpoint, _ = self.make_checkpoint()
        corrupt_part = self.source_root / checkpoint["parts"][1]["path"]
        corrupt_part.write_bytes(b"corrupted")
        destination = self.destination_root / "outputs" / "demo.pt"

        with self.assertRaises(ValueError):
            restore_checkpoint(self.source_root, self.destination_root, checkpoint)

        self.assertFalse(destination.exists())

    def test_restore_rejects_missing_part_without_destination(self):
        checkpoint, _ = self.make_checkpoint()
        missing_part = self.source_root / checkpoint["parts"][1]["path"]
        missing_part.unlink()
        destination = self.destination_root / "outputs" / "demo.pt"

        with self.assertRaises(FileNotFoundError):
            restore_checkpoint(self.source_root, self.destination_root, checkpoint)

        self.assertFalse(destination.exists())

    def test_restore_rejects_reordered_parts_without_destination(self):
        checkpoint, _ = self.make_checkpoint()
        checkpoint["parts"].reverse()
        destination = self.destination_root / "outputs" / "demo.pt"

        with self.assertRaises(ValueError):
            restore_checkpoint(self.source_root, self.destination_root, checkpoint)

        self.assertFalse(destination.exists())

    def test_restore_refuses_to_replace_mismatched_destination(self):
        checkpoint, _ = self.make_checkpoint()
        destination = self.destination_root / "outputs" / "demo.pt"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"unrelated checkpoint")

        with self.assertRaises(FileExistsError):
            restore_checkpoint(self.source_root, self.destination_root, checkpoint)

        self.assertEqual(destination.read_bytes(), b"unrelated checkpoint")

    def test_restore_replaces_destination_when_overwrite_is_requested(self):
        checkpoint, payload = self.make_checkpoint()
        destination = self.destination_root / "outputs" / "demo.pt"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"unrelated checkpoint")

        restored_path = restore_checkpoint(
            self.source_root, self.destination_root, checkpoint, overwrite=True
        )

        self.assertEqual(restored_path.read_bytes(), payload)

    def test_restore_preserves_valid_destination_without_overwrite(self):
        checkpoint, payload = self.make_checkpoint()
        destination = self.destination_root / "outputs" / "demo.pt"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(payload)
        modified_before = destination.stat().st_mtime_ns

        restored_path = restore_checkpoint(
            self.source_root, self.destination_root, checkpoint
        )

        self.assertTrue(restored_path.samefile(destination))
        self.assertEqual(destination.stat().st_mtime_ns, modified_before)

    def test_restore_rejects_destination_path_outside_root(self):
        checkpoint, _ = self.make_checkpoint(path="../outside.pt")
        outside_destination = self.root / "outside.pt"

        with self.assertRaises(ValueError):
            restore_checkpoint(self.source_root, self.destination_root, checkpoint)

        self.assertFalse(outside_destination.exists())

    def test_verify_rejects_part_path_outside_root(self):
        checkpoint, _ = self.make_checkpoint()
        checkpoint["parts"][0]["path"] = "../outside.part"

        with self.assertRaises(ValueError):
            verify_checkpoint(self.source_root, checkpoint)

    def test_verify_mode_does_not_create_checkpoint(self):
        checkpoint, _ = self.make_checkpoint()
        manifest_path = self.source_root / "manifest.json"
        manifest_path.write_text(
            json.dumps({"version": 1, "checkpoints": [checkpoint]}), encoding="utf-8"
        )
        destination = self.destination_root / "outputs" / "demo.pt"

        exit_code = main(
            [
                "--manifest",
                str(manifest_path),
                "--root",
                str(self.source_root),
                "--destination-root",
                str(self.destination_root),
                "--verify",
            ]
        )

        self.assertEqual(exit_code, 0)
        self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
