# Checkpoint Chunking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Store every dataset and checkpoint byte in the GitHub repository without exceeding its 2 GiB Git LFS object limit.

**Architecture:** The two rejected DiT checkpoints become ordered 1 GiB LFS chunks beside their original paths. A JSON manifest records file and chunk hashes, while a standard-library Python script verifies the chunks and recreates the original checkpoint atomically after cloning. The existing local commit is amended so its unreachable predecessor containing oversized LFS pointers is never pushed.

**Tech Stack:** Git, Git LFS, PowerShell/.NET file streams for the one-time split, Python 3.8+ standard library, `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-07-checkpoint-chunking-design.md`

## Global Constraints

- Preserve every byte of all datasets and checkpoints.
- GitHub rejects individual LFS objects over 2 GiB; every generated chunk must be at most 1,073,741,824 bytes (1 GiB).
- Keep the two original oversized `.pt` files on this machine; Git ignores only those exact paths after their chunks exist.
- Retain the existing `.h5` files and the 170 MiB VAE checkpoint as Git LFS objects.
- Use Python 3.8-compatible standard-library code only; no new dependency is permitted.

## Review Focus

- A reordered, missing, or corrupt chunk must fail verification without creating a final checkpoint file; test in Task 1.
- A valid existing checkpoint must not be overwritten unless `--overwrite` is supplied; test in Task 1.
- A temporary partial output must never be installed after a hash or byte-count mismatch; test in Task 1.
- Manifest paths must remain repository-relative and reject paths outside the requested destination root; test in Task 1.
- The amended history must no longer contain either rejected original checkpoint path; verify in Task 3.

---

### Task 1: Restore and verify oversized checkpoints

**Files:**
- Create: `scripts/restore_checkpoints.py`
- Create: `tests/test_restore_checkpoints.py`

**Interfaces:**
- Consumes: a JSON manifest with `checkpoints[]`, each containing `path`, `size_bytes`, `sha256`, and ordered `parts[]` entries with `path`, `size_bytes`, and `sha256`.
- Produces: `verify_checkpoint(root: Path, checkpoint: Mapping[str, Any]) -> None`, `restore_checkpoint(source_root: Path, destination_root: Path, checkpoint: Mapping[str, Any], overwrite: bool = False) -> Path`, and CLI flags `--manifest`, `--root`, `--destination-root`, `--verify`, and `--overwrite`.

- [ ] **Step 1: Write failing `unittest` cases**

Create tiny manifest fixtures and chunk files in a temporary directory. Test successful verification/restoration, rejection of a corrupt or missing part without a destination file, refusal to overwrite a mismatched destination, and rejection of a path escaping the destination root.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m unittest discover -s tests -p "test_restore_checkpoints.py" -v`

Expected: FAIL because `scripts.restore_checkpoints` does not exist.

- [ ] **Step 3: Implement `scripts/restore_checkpoints.py`**

Use 8 MiB stream buffers. Validate every repository-relative part path, each part's expected size and SHA-256, and the whole-file size and SHA-256. Write restorations to a sibling temporary file and replace the destination only after validation succeeds. `--verify` validates chunks without materializing a second full checkpoint.

- [ ] **Step 4: Run the unit tests to verify they pass**

Run: `python -m unittest discover -s tests -p "test_restore_checkpoints.py" -v`

Expected: all restoration safety tests PASS.

### Task 2: Materialize LFS-safe checkpoint chunks and metadata

**Files:**
- Modify: `.gitattributes`
- Create: `.gitignore`
- Create: `outputs/checkpoint_manifest.json`
- Create: six `outputs/**/ckpt/*.pt.part-###` chunk files

**Interfaces:**
- Consumes: the two local source files `outputs/ink_dit_11_13_10_23/ckpt/dit_epoch_1000.pt` and `outputs/ink_dit_tune_11_15_21_31/ckpt/dit_epoch_1.pt`.
- Produces: ordered one-GiB-or-smaller LFS chunks and a manifest consumable by Task 1's script.

- [ ] **Step 1: Add LFS and ignore rules**

Append `*.pt.part-* filter=lfs diff=lfs merge=lfs -text` to `.gitattributes`. Add only the two full-size source checkpoint paths to `.gitignore`; do not ignore the smaller VAE checkpoint or any dataset.

- [ ] **Step 2: Split and hash the two rejected checkpoint files**

Use a PowerShell/.NET buffered stream to create `.part-000`, `.part-001`, and `.part-002` siblings at most 1 GiB each. Compute SHA-256 and byte counts for each part and for each original file; write those values into `outputs/checkpoint_manifest.json` in the interface format above.

- [ ] **Step 3: Validate physical chunking without duplicate reconstruction**

Run: `python scripts/restore_checkpoints.py --verify`

Expected: both checkpoints verify against their original whole-file hashes and byte counts without writing any new full-size checkpoint.

- [ ] **Step 4: Stage the safe representation**

Remove only the two original oversized paths from Git's index with `git rm --cached -- <path>`, then run `git add --all`. Confirm `git lfs ls-files` lists four `.h5` files, one VAE `.pt`, and six `.pt.part-*` chunks.

### Task 3: Amend, validate, and publish a pushable history

**Files:**
- Modify: Git index and local `main` commit

**Interfaces:**
- Consumes: the staged representation from Tasks 1 and 2.
- Produces: one local commit atop `origin/main` that contains chunks rather than rejected full-size DiT LFS pointers.

- [ ] **Step 1: Verify staged repository coverage and LFS limits**

Compare all non-`.git` working-tree paths with `git ls-files --cached`; ensure there are no untracked project files. Check every `*.pt.part-*` size is at most 1 GiB and run `git diff --cached --check`.

- [ ] **Step 2: Amend the existing local commit**

Run: `git commit --amend --no-edit`

This replaces the local-only commit whose tree contained rejected full-size LFS pointers, leaving a single publishable commit based on `origin/main`.

- [ ] **Step 3: Verify the amended history and planned LFS push**

Run: `git log --oneline origin/main..main`, `git diff --name-status origin/main..main`, `git lfs ls-files`, and `git lfs push --dry-run origin main`. Confirm there is exactly one outgoing commit, neither rejected full-size DiT path appears in its tree, and all LFS objects are below the GitHub limit.

- [ ] **Step 4: Push and confirm the remote ref**

Run: `git push origin main`, then `git ls-remote origin refs/heads/main`.

Expected: the push succeeds and the remote `main` commit equals local `HEAD`.
