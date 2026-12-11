# Code accompanying "When Single Episodes Guide Decisions, the Hippocampus and vmPFC Reinstate the Moment of Learning"

- `task/` is an implementation of the hybrid episodic-incremental decision task used in the paper, adapted from [Duncan et al. (2019)](https://psycnet.apa.org/record/2019-56925-002). NOTE: this is a re-implementation; the data in the paper were collected with an fMRI-friendly version of the task coded in MATLAB. See `task/README.md`.
- `fmri_analysis/` contains code for all analyses and figures:
    - `behavior.ipynb` reproduces the behavioral analyses and figures (helpers in `behavior_plotting_fxns.py`); `rmodels.R` fits the mixed-effects models.
    - `neural_patterns.ipynb` reproduces the multivoxel pattern analyses of the hippocampus and vmPFC (RSA linear models and decoding; helpers in `neural_helpers.py`), using patterns extracted with NiBetaSeries.
    - `scripts/univariate/` runs the univariate GLMs in FSL: EV construction (`evs/`), designs (`glms/`), the first-, subject- and group-level scripts, `make_univariate_figs.py` (figures) and `make_univariate_report.py` (writes `univariate_report.html`). *NOTE* see [docs/GLMS.md](docs/GLMS.md) for all univariate modeling details.
    - `scripts/multivariate/` runs NiBetaSeries and extracts ROI patterns.
    - `scripts/misc/` holds one-off data-preparation scripts.
    - `data/` holds behavioral data, model fits, EV files and group-level results; `figures/` holds the figures from the notebooks and `make_univariate_figs.py` (the PNGs are tracked; `data/` is gitignored).
