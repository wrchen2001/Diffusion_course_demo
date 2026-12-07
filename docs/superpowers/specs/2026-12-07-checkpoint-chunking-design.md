# Checkpoint chunking design

## Intent

Store the complete demo repository in GitHub while preserving the bytes of
every dataset and checkpoint. GitHub rejected two 2.78 GiB checkpoint files
because this repository's Git LFS object limit is 2 GiB.

## Goals

- Keep all existing source, configuration, dataset, and checkpoint content.
- Store every large object in Git LFS.
- Make the two oversized checkpoints reconstructable at their original paths.
- Verify reconstructed files with recorded SHA-256 hashes.

## Non-goals

- Change model architectures, training code, or checkpoint contents.
- Delete the original local checkpoint files.
- Require third-party storage beyond GitHub and Git LFS.

## Approaches considered

1. **Git LFS chunks (selected):** split each rejected checkpoint into 1 GiB
   chunks, track those chunks with LFS, and provide a Python restoration tool.
   This retains every byte in GitHub and stays below the 2 GiB object limit.
2. **Increase the GitHub LFS limit:** would retain the existing layout but
   depends on an account-plan change outside this repository.
3. **External model hosting:** avoids the LFS limit but does not place all
   requested files in GitHub.

## Design

- The two files larger than 2 GiB are split into sibling files named
  `<checkpoint>.part-000`, `<checkpoint>.part-001`, and so on, each at most
  1 GiB.
- `.gitattributes` tracks `*.pt.part-*` with Git LFS; existing `.h5` files and
  the smaller VAE checkpoint remain tracked as ordinary LFS objects.
- `outputs/checkpoint_manifest.json` records each reconstructed path, byte
  size, ordered part names, and whole-file SHA-256 hash.
- `scripts/restore_checkpoints.py` restores any missing oversized checkpoint
  after `git lfs pull`. It writes to a temporary file, verifies the hash, and
  atomically installs the original filename.
- `.gitignore` ignores only the two full-size source checkpoint paths. The
  originals stay on this machine, while the repository contains their LFS
  chunks and reconstruction metadata.

## Validation

- Confirm every chunk is at most 1 GiB and is listed by `git lfs ls-files`.
- Reconstruct both checkpoints into a temporary directory and compare each
  SHA-256 hash and byte count with the originals.
- Verify the working tree has no untracked project files before committing.
- Push `main` and confirm the remote commit changed.
