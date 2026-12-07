"""Verify and restore Git LFS checkpoint chunks after cloning the repository."""

import argparse
import hashlib
import json
import os
import uuid
from pathlib import Path
from typing import Any, List, Mapping, Optional, Sequence


BUFFER_SIZE = 8 * 1024 * 1024


def _require_mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("{} must be an object".format(label))
    return value


def _require_nonnegative_integer(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("{} must be a non-negative integer".format(label))
    return value


def _require_sha256(value: Any, label: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError("{} must be a SHA-256 hex digest".format(label))
    try:
        int(value, 16)
    except ValueError as error:
        raise ValueError("{} must be a SHA-256 hex digest".format(label)) from error
    return value.lower()


def _resolve_relative_path(root: Path, relative_path: Any, label: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path:
        raise ValueError("{} must be a non-empty relative path".format(label))

    relative = Path(relative_path)
    if relative.is_absolute() or relative.drive:
        raise ValueError("{} must be relative to the repository root".format(label))

    resolved_root = root.resolve()
    resolved_path = (resolved_root / relative).resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError("{} escapes the repository root".format(label)) from error
    return resolved_path


def _checkpoint_fields(checkpoint: Mapping[str, Any]):
    checkpoint = _require_mapping(checkpoint, "checkpoint")
    destination_path = checkpoint.get("path")
    expected_size = _require_nonnegative_integer(
        checkpoint.get("size_bytes"), "checkpoint size_bytes"
    )
    expected_hash = _require_sha256(checkpoint.get("sha256"), "checkpoint sha256")
    parts = checkpoint.get("parts")
    if not isinstance(parts, list) or not parts:
        raise ValueError("checkpoint parts must be a non-empty list")
    return destination_path, expected_size, expected_hash, parts


def _validated_part(root: Path, part: Any):
    part = _require_mapping(part, "checkpoint part")
    path = _resolve_relative_path(root, part.get("path"), "checkpoint part path")
    expected_size = _require_nonnegative_integer(
        part.get("size_bytes"), "checkpoint part size_bytes"
    )
    expected_hash = _require_sha256(part.get("sha256"), "checkpoint part sha256")
    return path, expected_size, expected_hash


def _stream_hash(path: Path, whole_file_hash: Optional[Any] = None) -> tuple:
    size = 0
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while True:
            block = source.read(BUFFER_SIZE)
            if not block:
                break
            size += len(block)
            digest.update(block)
            if whole_file_hash is not None:
                whole_file_hash.update(block)
    return size, digest.hexdigest()


def verify_checkpoint(root: Path, checkpoint: Mapping[str, Any]) -> None:
    """Verify part-level and whole-checkpoint hashes without creating output."""

    _, expected_size, expected_hash, parts = _checkpoint_fields(checkpoint)
    whole_file_hash = hashlib.sha256()
    total_size = 0

    for part in parts:
        part_path, part_size, part_hash = _validated_part(root, part)
        if not part_path.is_file():
            raise FileNotFoundError(str(part_path))
        actual_size, actual_hash = _stream_hash(part_path, whole_file_hash)
        if actual_size != part_size:
            raise ValueError(
                "checkpoint part has {} bytes; expected {}: {}".format(
                    actual_size, part_size, part_path
                )
            )
        if actual_hash != part_hash:
            raise ValueError("checkpoint part SHA-256 mismatch: {}".format(part_path))
        total_size += actual_size

    if total_size != expected_size:
        raise ValueError(
            "checkpoint has {} bytes; expected {}".format(total_size, expected_size)
        )
    if whole_file_hash.hexdigest() != expected_hash:
        raise ValueError("checkpoint SHA-256 mismatch")


def _destination_is_valid(destination: Path, expected_size: int, expected_hash: str) -> bool:
    if not destination.is_file():
        return False
    actual_size, actual_hash = _stream_hash(destination)
    return actual_size == expected_size and actual_hash == expected_hash


def restore_checkpoint(
    source_root: Path,
    destination_root: Path,
    checkpoint: Mapping[str, Any],
    overwrite: bool = False,
) -> Path:
    """Restore a checkpoint atomically after validating all of its chunks."""

    destination_path, expected_size, expected_hash, parts = _checkpoint_fields(checkpoint)
    destination = _resolve_relative_path(
        destination_root, destination_path, "checkpoint path"
    )

    verify_checkpoint(source_root, checkpoint)

    if destination.exists():
        if not overwrite:
            if _destination_is_valid(destination, expected_size, expected_hash):
                return destination
            raise FileExistsError("destination exists and does not match: {}".format(destination))
        if destination.is_dir():
            raise FileExistsError("destination is a directory: {}".format(destination))

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(
        ".{}.{}.tmp".format(destination.name, uuid.uuid4().hex)
    )
    try:
        with temporary.open("xb") as output:
            for part in parts:
                part_path, _, _ = _validated_part(source_root, part)
                with part_path.open("rb") as source:
                    while True:
                        block = source.read(BUFFER_SIZE)
                        if not block:
                            break
                        output.write(block)

        if not _destination_is_valid(temporary, expected_size, expected_hash):
            raise ValueError("restored checkpoint failed final validation")
        os.replace(str(temporary), str(destination))
    except BaseException:
        if temporary.exists():
            temporary.unlink()
        raise

    return destination


def _load_manifest(path: Path) -> List[Mapping[str, Any]]:
    with path.open("r", encoding="utf-8") as manifest_file:
        manifest = json.load(manifest_file)
    manifest = _require_mapping(manifest, "manifest")
    checkpoints = manifest.get("checkpoints")
    if not isinstance(checkpoints, list) or not checkpoints:
        raise ValueError("manifest checkpoints must be a non-empty list")
    return checkpoints


def main(argv: Optional[Sequence[str]] = None) -> int:
    repository_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Verify and restore checkpoint files from Git LFS chunks."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=repository_root / "outputs" / "checkpoint_manifest.json",
    )
    parser.add_argument("--root", type=Path, default=repository_root)
    parser.add_argument("--destination-root", type=Path, default=repository_root)
    parser.add_argument(
        "--verify",
        action="store_true",
        help="verify chunks only; do not create checkpoint files",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="replace an existing checkpoint after verification",
    )
    arguments = parser.parse_args(argv)

    checkpoints = _load_manifest(arguments.manifest)
    for checkpoint in checkpoints:
        if arguments.verify:
            verify_checkpoint(arguments.root, checkpoint)
            print("verified {}".format(checkpoint["path"]))
        else:
            destination = restore_checkpoint(
                arguments.root,
                arguments.destination_root,
                checkpoint,
                overwrite=arguments.overwrite,
            )
            print("restored {}".format(destination))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
