# Diffusion_course_demo

> Course: [Course Name]  
> Author: [Your Name / Student ID]  
> Purpose: Course assignment, learning, and reproducibility study.

## Overview

This repository is a course-project reproduction and demo implementation
based on **DiffInk**. It includes model code, configuration files, selected
data files, training/validation scripts, and demo checkpoints.

This is not an official implementation of DiffInk, and this repository does
not claim any original methodological contribution.

## Original Project and Acknowledgements

The code structure, model implementation, and training pipeline are mainly
based on and reproduced from:

- [DiffInk Official Repository](https://github.com/awei669/DiffInk)
- [DiffInk: Glyph- and Style-Aware Latent Diffusion Transformer for Text to Online Handwriting Generation](https://openreview.net/forum?id=XKOEQFKFdL)

We sincerely thank the original authors for their open-source contribution.

## Repository Contents

- `model/`: VAE, DiT, diffusion process, and related model implementations
- `dataset/` and `datas/`: dataset loading code, metadata, and experiment data
- `trainer/` and `scripts/`: training utilities and shell scripts
- `configs/`: training, fine-tuning, and validation configurations
- `outputs/`: demo checkpoints
- `train_vae_ddp.py`, `train_dit_ddp.py`, `tune_dit_ddp.py`, and `val_dit.py`:
  entry points for training, fine-tuning, and validation

## Large Files and Checkpoints

Datasets and model checkpoints are stored with Git LFS.

GitHub limits individual Git LFS objects to 2 GiB. The two larger DiT
checkpoints are therefore stored as 1 GiB LFS chunks, with their hashes in
`outputs/checkpoint_manifest.json`.

After cloning the repository, download the LFS objects and validate the
chunks without creating duplicate checkpoint files:

```bash
git lfs pull
python scripts/restore_checkpoints.py --verify
