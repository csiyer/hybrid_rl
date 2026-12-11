# fMRI Analysis 

This repo describes behavioral, univariate, and mulivariate fMRI analyses. 

The behavioral anlayses are implemented in the `behavior.ipynb` notebook and `rmodels.R`.

Univariate analyses are implemented in `scripts/univariate`. See [docs/GLMS.md](../docs/GLMS.md) for all details.

Multivoxel trial-level patterns were estimated with Least Squares Separate (LSS) models in NiBetaSeries (`scripts/multivariate/run_nibs.sh`), extracted from the hippocampus, vmPFC and A1 ROIs (`scripts/multivariate/extract_patterns.py`), and analyzed in `neural_patterns.ipynb` (RSA linear models and decoding). The files needed to rerun them on Ginsburg are listed in `hybrid_mri_CSI/ginsburg_layout.md` on Engram.