# Diffusion_course_demo

## Restoring the DiT checkpoints

GitHub limits individual Git LFS objects to 2 GiB. The two larger DiT
checkpoints are therefore stored as 1 GiB LFS chunks, with their hashes in
`outputs/checkpoint_manifest.json`.

After cloning the repository, download the LFS objects and validate the
chunks without creating duplicate checkpoint files:

```bash
git lfs pull
python scripts/restore_checkpoints.py --verify
```

Then restore the two original `.pt` files at their expected paths:

```bash
python scripts/restore_checkpoints.py
```

Use `--overwrite` only when you intentionally want to replace an existing
checkpoint.
