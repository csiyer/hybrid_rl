# EV files

Scripts that build the trial-wise measures and the FSL 3-column EV files used by the univariate GLMs
([`docs/GLMS.md`](../../../../docs/GLMS.md)). All are run locally from `fmri_analysis/`. The EV files themselves live with the task data,
in `<sub>_output/EV_files/<name>_run<r>.txt`, on the locker (`shohamy_from_labshare/rgerraty/hybrid_mri/behavior/`)
and on Ginsburg (`hybrid_mri_CSI/behavior/`); local copies of the newer ones are in `data/ev_files/` (gitignored).

| Step | Script | Input | Output |
|---|---|---|---|
| 1 | `make_new_evs.py` | task `.mat` files on the locker, `data/hybrid_data.csv` | all standard choice/feedback EVs (`choice*`, `FB*`, `oldval`, `rt`, `inval`, `respL/R`, the original `choice_eplik`/`FB_eplik_enc`) |
| 2 | `compute_ep_lik.R` | `data/hybrid_data.csv`, posterior samples `data/stanfit_hybridrl` (and `data/stanfit_rl`) | `data/ep_lik/ep_lik_alt.csv`: the episodic and incremental likelihoods per trial (simple, full and single models; below) |
| 3 | `make_eplik_evs.py` | step 1 EVs (onsets), step 2 | `data/ev_files/ep_lik_v2/`: `choice_eplik_altval`, `FB_eplik_enc_altval` (model 1), the `_alt` versions, and `choice_eplik_red`, `FB_eplik_enc_red`, `choice_inclik_red` (simple: `other_models/model1_eplik_simplemodels`) and `choice_inclik_full` (full); `data/ep_lik/ep_lik_alt_trials.csv` (with encoding-shifted values) |
| 4 | `make_enc_evs.py <behavior dir> <out>` | step 1 EVs, step 3 trial table | `data/ev_files/encoding/`: within-run-centred feedback EVs for model 4 (`FB_enc_altval_c`, `FB_revT_new_c`, `FB_revT_old_c`, `FB_revTxenc_altval_c`, `FB_payxenc_altval_c`, `FB_revTxpayxenc_altval_c`; the `red` versions for `model4_encoding_simplemodels`, `eplik` for the single-model ep_lik) |
| 5 | `make_revt_evs.py <behavior dir> <out>` | step 1 EVs | `data/ev_files/followup/`: EVs for the reversal models (`model3_values_encrevt` in `../glms/other_models/`; the never-run `csi_model3_sme` / `csi_model3_payrevt` are archived) |

Steps 3–5 reuse the onsets and durations of existing EVs and check every row against the trial it belongs to
(outcome, revT, old/new and the original ep_lik values); they stop with an error on any mismatch. After building, copy
new EVs to Ginsburg and the locker (new files only), e.g. `rsync -a --ignore-existing data/ev_files/ep_lik_v2/ <dest>/`.

## The episodic likelihood

`compute_ep_lik.R` recomputes, for every trial and posterior sample of the hybrid model
(η = b1 + b2·ΔQ + b3·OldRed + b4·OldValRed + b5·PrevRed), the log-probability of the observed choice under the
full model and under reduced models, and averages over samples. Three families (see the script's header):

- **Simple models (replication: `other_models/model1_eplik_simplemodels`, `model4_encoding_simplemodels`)**
  - `ep_simple` (legacy `Ep_lik_red`): log p(choice | b2·ΔQ + b4·OldValRed) − log p(choice | b2·ΔQ)
  - `inc_simple` (`Inc_lik_red`): log p(choice | b2·ΔQ + b4·OldValRed) − log p(choice | b4·OldValRed)
- **Full models (main result: `model1_eplik`, `model4_encoding`)**
  - `ep_full` (`Ep_lik_alt_val`): log p(choice | η) − log p(choice | η − b4·OldValRed)
  - `inc_full` (`Inc_lik_full`): log p(choice | η) − log p(choice | η − b2·ΔQ)
  - `ep_full_fam` (`Ep_lik_alt`): log p(choice | η) − log p(choice | η − b3·OldRed − b4·OldValRed)
- **Single models (previous paper version, `other_models/model1_eplik_singlemodels`)**
  - `ep_single_fam`: log p(choice | b3·OldRed + b4·OldValRed) = the original `Ep_lik` in `hybrid_data.csv` (r = .99994)
  - `inc_single_bias`: log p(choice | b1 + b2·ΔQ) = the original `Inc_lik` (r = .99998)
  - `ep_single`, `inc_single`: the same without familiarity / bias (= Stan's `log_lik_ep`, `log_lik_inc`)

The episodic difference measures are exactly 0 on new trials. `Rscript compute_ep_lik.R` writes every measure (plus
the legacy names that `make_eplik_evs.py` reads) to `data/ep_lik/ep_lik_alt.csv`; `--out <file> <measure ...>` writes
only the named measures. The script checks that its recomputation reproduces Stan's generated quantities and the
original `Ep_lik`. The EV files keep their original names: `choice_eplik_red` / `choice_inclik_red` /
`FB_eplik_enc_red` (simple), `choice_eplik_altval` / `choice_inclik_full` / `FB_eplik_enc_altval` (full),
`choice_eplik` / `choice_inclik` / `FB_eplik_enc` (single).

## Encoding-shifted values

Each old trial's value is placed on the feedback of the earlier trial where its object first appeared (matched on
`encTrialNum`). In model 4 these values are centred within run over encoding trials; new objects that never return
are set to 0 (the run mean) so they add nothing to the slope. The revT × ep_lik_enc interaction is the product of the
centred terms (built here rather than with FSL's interaction EVs, whose centring mixed in old/new differences).
