# Univariate GLMs

Here, we implement four GLMs to evaluate univariate activity during the hybrid incremental-episodic task. Each model is run at the first level (run), combined across runs within each subject (fixed effects), and tested at the group level (FLAME 1 mixed effects, n = 31).

| Model | Question | Key contrasts |
|---|---|---|
| `model1_eplik` | Which regions are more active when a choice is driven by episodic memory? | Episodic likelihood during choice (`ep_lik`), incremental likelihood during choice (`inc_lik`), episodic-incremental (`ep-inc`), encoding-shifted episodic likelihood during feedback (`eplik_enc`), reward outcome during feedback (`outcome`), prediction error during feedback (`pe`), overall old vs. new trials (`old-new`) |
| `model2_memopt` | The same question, non-parametrically | memory optimal vs. non-optimal choices (`mem`), same shifted onto encoding trial feedback (`submem`) |
| `model3_values` | Which regions carry the values themselves (deck value, old card value) during choice? | Q-value of chosen deck (`qchose`), old card value (`oldval`), interaction (`qchoseXoldval`) |
| `model4_encoding` | Does activity when a card's value is first learned (feedback) predict later episodic use, and does this change over a reversal? | encoding-shifted episodic likelihood (`ep_lik_enc`), trials since reversal on new trials (`revt_new`), trials since reversal on old trials (`revt_old`), difference (`revt_new-old`), interaction with episodic encoding (`revtxep_lik_enc`), interaction with outcome (`revtxoutcome`), outcome × episodic encoding (`outcomexep_lik_enc`), three-way interaction (`revtxoutcomexep_lik_enc`), overall new vs old trial feedback (`new-old`), outcome (`outcome`). The encoding terms are null. |

Other informative models, not reported as main results, are in [`other_models/`](#other-models).


## Task events and shared regressors

Each trial has a **choice** period (two decks are shown; on *old* trials one deck carries an object seen earlier in the task, whose value the subject may remember) and a **feedback** period (the outcome, $0–$1). Trials are **new** (both objects new) or **old** (one object old).

All EVs are custom 3-column files (onset, duration, value), one per run, built by the scripts in [`scripts/univariate/evs/`](../fmri_analysis/scripts/univariate/evs/)
(see [`scripts/univariate/evs/README.md`](../fmri_analysis/scripts/univariate/evs/README.md)). Unless noted:

- Choice-period EVs start at stimulus onset and last a fixed 1.5 s.
  - this is so RT-duration regressors can be added to model RT
- Feedback-period EVs start at feedback onset and last for the feedback (1.5 s).
- Parametric values are entered as they are (FEAT does not demean 3-column EVs), so each parametric EV is
  accompanied by an unmodulated EV for the same events.

Nuisance regressors present in every model:

| EV | Events | Duration | Value |
|---|---|---|---|
| `rt` | all valid choices | reaction time | 1 |
| `inval` | missed trials (no response) | choice onset to end of feedback | 1 |
| `left`, `right` | button presses | 0 s (stick) | 1 |
| 24 motion confounds | every volume | – | 6 motion parameters, their derivatives, squares, and squared derivatives |

All task EVs are convolved with a double-gamma HRF with temporal derivatives, high-pass filtered like the data (100 s), and the model is fitted with FILM prewhitening.


## The episodic and incremental likelihoods

Choices are fit with the hybrid RL model (`hybrid1_rl.stan`; hierarchical, 4,000 posterior samples). On each trial the probability of choosing the red deck is

    logit p(red) = η = b1 + b2·(Q_red − Q_blue) + b3·OldRed + b4·OldValRed + b5·PrevRed
                      bias   incremental (deck) value  familiarity  old card value   stay (previous choice)

where `OldRed` = ±0.5 when the old object is on the red/blue deck (0 on new trials), `OldValRed` = ±(old card value − 0.5), and `PrevRed` = ±0.5 for having chosen red/blue on the previous trial.

The main analyses use the **full models**: what each source of value adds to the full hybrid model (bias, familiarity and previous choice included; ΔQ = Q_red − Q_blue):

    ep_lik  = mean over posterior samples m of [ log p(choice | η) − log p(choice | η − b4·OldValRed) ]
    inc_lik = mean over posterior samples m of [ log p(choice | η) − log p(choice | η − b2·ΔQ) ]

`ep_lik` is positive when the remembered card value makes the observed choice more likely than the rest of the model does without it, negative when it makes it less likely, and exactly 0 on new trials, so new trials need no separate coding. `inc_lik` is the same for the deck values, on all valid trials. Both are differences of log-likelihoods within one model, so `ep-inc` compares them on the same scale.

Two other definitions are reported as replications ([`other_models/`](#other-models)):

- **Simple models** (`model1_eplik_simplemodels`): the same differences with only the two values in the model: log p(choice | b2·ΔQ + b4·OldValRed) − log p(choice | b2·ΔQ), and the mirror with b4·OldValRed removed. The results are very similar.
- **Single models** (`model1_eplik_singlemodels`, the previous version of the paper): log p(choice | b3·OldRed + b4·OldValRed) and log p(choice | b1 + b2·ΔQ), absolute log-likelihoods under each source alone. They are on different scales, so their `ep-inc` is not interpretable.

All are computed by [`scripts/univariate/evs/compute_ep_lik.R`](../fmri_analysis/scripts/univariate/evs/compute_ep_lik.R) (columns `ep_full`, `inc_full`, `ep_simple`, `inc_simple`, `ep_single_fam`, `inc_single_bias`, and value-only versions `ep_single`, `inc_single`).

**Encoding-shifted episodic likelihood** (`ep_lik_enc`): the `ep_lik` of an old trial, placed on the feedback period of the earlier trial where that object first appeared and its value was shown. It estimates how much the value learned at that moment is later used. Models 1 and 4 use the full `ep_lik`.


## Models

Every contrast below also has a `neg_` version (weights × −1), so both directions get a cluster-corrected map.

### 1. `model1_eplik`

Here, we ask which regions are more active when a choice is driven by episodic memory. `ep_lik` and `inc_lik` are parametric regressors during choice, and `ep_lik_enc` is placed on the feedback where each object was first seen. Outcome and prediction error are included at feedback.

| # | EV | Events | Value | File |
|---|---|---|---|---|
| 1 | `choice_oldt` | old-trial choices | 1 | `choice_oldt` |
| 2 | `choice` | all valid choices | 1 | `choice` |
| 3 | `inc_lik` | all valid choices | incremental likelihood | `choice_inclik_full` |
| 4 | `ep_lik` | old-trial choices | episodic likelihood | `choice_eplik_altval` |
| 5 | `fb` | all feedback | 1 | `FB` |
| 6 | `fb_eplik_enc` | feedback of trials whose object later returns | encoding-shifted ep_lik | `FB_eplik_enc_altval` |
| 7 | `outcome` | all feedback | outcome ($0–$1) | `FBpay` |
| 8 | `pe` | all feedback | prediction error (outcome − Q_chosen) | `FB_pe` |
| 9–12 | `rt`, `inval`, `left`, `right` | nuisance | | |

| Contrast | Weights |
|---|---|
| `ep_lik` | EV4 |
| `inc_lik` | EV3 |
| `ep-inc` | EV4 − EV3 |
| `eplik_enc` | EV6 |
| `outcome` | EV7 |
| `pe` | EV8 |
| `old-new` | EV1 |

`outcome` and `pe` are both in the model, so `outcome` is the outcome effect at fixed PE (i.e. the expected value) and `pe` is PE at fixed outcome; neither is reported from this model (model 3 has PE alone at feedback). Ran first (2026-12-08) as `followup/model1_eplik_matched`; on 2026-12-09–10 it was `other_models/model1_eplik_fullmodels`, while the simple version was the main model.


### 2. `model2_memopt`

Here, we capture the same effect non-parametrically. An old-trial choice is *memory-optimal* if it picks the old object's deck when its value is ≥ $0.60 or avoids it when ≤ $0.40, and *non-optimal* otherwise. Because memory-optimal choices often agree with the deck values, we also code whether the choice followed the higher-valued deck. At feedback, encoding trials are split by whether the later choice on that object was memory-optimal.

| # | EV | Events | Value | File |
|---|---|---|---|---|
| 1 | `choice_oldt` | old-trial choices | 1 | `choice_oldt` |
| 2 | `choice_oldt_opt-nonopt` | old-trial choices | +1 memory-optimal, −1 non-optimal | `choice_oldt_opt-nonopt` |
| 3 | `choice_oldt_qdiff` | old-trial choices | +1 if the chosen deck had the higher Q value, −1 if lower | `choice_oldt_qdiff-bin` |
| 4 | `choice_noc` | new-trial choices | 1 | `choice_noc` |
| 5 | `fb` | all feedback | 1 | `FB` |
| 6 | `fb_enc_opt` | feedback of encoding trials whose later choice was memory-optimal | 1 | `FB_enc_opt` |
| 7 | `fb_enc_nonopt` | feedback of encoding trials whose later choice was non-optimal | 1 | `FB_enc_nonopt` |
| 8–11 | `rt`, `inval`, `left`, `right` | nuisance | | |
| 12 | `outcome` | all feedback | outcome | `FBpay` |

| Contrast | Weights |
|---|---|
| `mem` | EV2 |
| `submem` | EV6 − EV7 |

Subject 7, run 1 is left out of this model: it has no old trial where the deck values disfavoured the choice, so EV3 equals EV1 and the design is rank-deficient.


### 3. `model3_values`

Here, we ask which regions carry the values themselves rather than how likely they are to be used: the chosen deck's Q value, the old card's value, and their interaction during choice, with prediction error at feedback.

| # | EV | Events | Value | File |
|---|---|---|---|---|
| 1 | `choice_oldt` | old-trial choices | 1 | `choice_oldt` |
| 2 | `choice_newt` | new-trial choices | 1 | `choice_noc` |
| 3 | `qchose` | all valid choices | Q value of the chosen deck | `choice_Qchose` |
| 4 | `oldval` | old-trial choices | old card value − 0.5 | `oldval` |
| 5 | `fb` | all feedback | 1 | `FB` |
| 6–9 | `rt`, `inval`, `left`, `right` | nuisance | | |
| 10 | `qchoseXoldval` | FSL interaction of EV3 × EV4 | each centred at (max + min) / 2 | – |
| 11 | `pe` | all feedback | prediction error | `FB_pe` |

| Contrast | Weights |
|---|---|
| `qchose` | EV3 |
| `oldval` | EV4 |
| `qchoseXoldval` | EV10 |

Because of the interaction, `qchose` and `oldval` are effects at the center of the other variable. `pe` at feedback is correlated with `qchose` at choice (within-subject r ≈ −0.46).


### 4. `model4_encoding`

Here, we look at feedback, when a card's value is first learned. It builds on `eplik_enc` from model 1 and adds time since the last reversal (revT), since behaviourally, objects encoded later after a reversal are used less, and the outcome shown with the new object. All values are centred within run over their own events, and the interactions are built explicitly rather than with FSL's interaction EVs. The products involving `ep_lik_enc` are defined on encoding trials (new objects that come back later) and are 0 for new objects that never return.

| # | EV | Events | Value | File |
|---|---|---|---|---|
| 1 | `choice` | all valid choices | 1 | `choice` |
| 2 | `fb` | all feedback | 1 | `FB` |
| 3 | `fb_newt` | new-object feedback | 1 | `FB_noc` |
| 4 | `fb_pay` | all feedback | outcome | `FBpay` |
| 5 | `fb_ep_lik_enc` | new-object feedback | encoding-shifted ep_lik (0 for objects that never return) | `FB_enc_altval_c` |
| 6–9 | `inval`, `rt`, `left`, `right` | nuisance | | |
| 10 | `revt_new` | new-object feedback | trials since reversal | `FB_revT_new_c` |
| 11 | `revt_old` | old-object feedback | trials since reversal | `FB_revT_old_c` |
| 12 | `revtxep_lik_enc` | encoding trials | revT × ep_lik_enc | `FB_revTxenc_altval_c` |
| 13 | `pay_new` | new-object feedback | outcome | `FB_pay_new_c` |
| 14 | `revtxpay_new` | new-object feedback | revT × outcome | `FB_revTxpay_new_c` |
| 15 | `pay_newxep_lik_enc` | encoding trials | outcome × ep_lik_enc | `FB_payxenc_altval_c` |
| 16 | `revtxpay_newxep_lik_enc` | encoding trials | revT × outcome × ep_lik_enc | `FB_revTxpayxenc_altval_c` |

| Contrast | Weights |
|---|---|
| `ep_lik_enc` | EV5 |
| `revt_new` | EV10 |
| `revt_old` | EV11 |
| `revt_new-old` | EV10 − EV11 |
| `revtxep_lik_enc` | EV12 |
| `revtxoutcome` | EV14 |
| `outcomexep_lik_enc` | EV15 |
| `revtxoutcomexep_lik_enc` | EV16 |
| `new-old` | EV3 |
| `outcome` | EV4 |

Because `pay_new` (EV13) adds an extra outcome slope on new-object feedback, `outcome` (EV4) is the outcome slope on old-object feedback; on new-object feedback it is EV4 + EV13. In the version run first, which had no `pay_new`, `outcome` was the slope over all feedback.

Model 4 uses the full-model `ep_lik`, like model 1 (run 2026-12-09; it was `other_models/model4_encoding_fullmodels` until 2026-12-10). The same model with the simple `ep_lik` (run 2026-12-09) is `other_models/model4_encoding_simplemodels`. The version run first (Dec 2026, EVs 1–12 only, with a gamma HRF on `rt`) is `archive/glms/fsl/model4_encoding_no_outcome_interactions.fsf` (repo-root `archive/`, local only).


## Levels & Pipelines

- [`scripts/univariate/glms/subject_fixed_effects.fsf`](../fmri_analysis/scripts/univariate/glms/subject_fixed_effects.fsf) combines a subject's runs (fixed effects).
- [`scripts/univariate/glms/group_mixed_effects.fsf`](../fmri_analysis/scripts/univariate/glms/group_mixed_effects.fsf) tests the group mean (FLAME 1, n = 31).

Group maps keep FEAT's cluster correction (z > 2.3, p < .05) plus a `_z31` re-clustering (z > 3.1) of the same zstat. The hippocampus is tested two ways, both reported: randomise voxelwise FWE within the 933-voxel Harvard–Oxford mask (`hipp_randomise.sh`), and FLAME z clusters at z > 2.3 / 3.1 with GRF cluster p within the mask (SVC, `hipp_svc.sh`; used for the figures).

Scripts (in [`scripts/univariate/`](../fmri_analysis/scripts/univariate/)): `run_1st_and_sub_level.sh` (first and subject level), `run_group_level.sh` (group level and `_z31`), `hipp_randomise.sh` (hippocampal small-volume correction with randomise, voxelwise FWE), `hipp_svc.sh` (cluster-level GRF correction within the hippocampus), `recluster_group.sh` (`_z31`), `cleanup_model.sh`; `submit_models.sh` chains them on Ginsburg, `sync_results.sh` downloads results (local report subset + Engram), `upload_evs.sh` copies EVs and scripts to Ginsburg. Figures: `make_univariate_figs.py` → `fmri_analysis/figures/`; report: `make_univariate_report.py` → `fmri_analysis/univariate_report.html` (embeds those figures). Runs listed in [`scripts/univariate/exclusions.txt`](../fmri_analysis/scripts/univariate/exclusions.txt) are left out of a model's first and subject level (currently `model2_memopt` subject 07 run 1, which has no deck-disfavoured old trial).

An fMRIPrep rerun of these models was tried and not used; its pipeline is in the repo-root `archive/univariate_removed_20261210/fmriprep_version/` (local only).


## Files in [`scripts/univariate/glms/`](../fmri_analysis/scripts/univariate/glms/)

| File | What |
|---|---|
| `model1_eplik.fsf` … `model4_encoding.fsf` | the four final first-level designs (Ginsburg paths; `XXSUBXX`/`XXRUNXX` are filled in by [`scripts/univariate/run_1st_level.sh`](../fmri_analysis/scripts/univariate/run_1st_level.sh)). These are frozen: they are the record of what was run. |
| `subject_fixed_effects.fsf`, `group_mixed_effects.fsf` | subject- and group-level templates |
| `other_models/` | other informative models ([below](#other-models)) |
| `make_glms.py` | builds the derived designs in `other_models/` from the final designs (drop, swap or add EVs; contrasts rebuilt from EV titles) |

The final designs were originally built from earlier base designs by `make_glms_until_2026-12-09.py`; that script, the base designs, earlier versions and exploratory models are in the repo-root [`archive/glms/`](../archive/glms/) (gitignored, so local only): FSL designs in [`fsl/`](../archive/glms/fsl/README.md), fMRIPrep designs in [`fmriprep/`](../archive/glms/fmriprep/README.md), and the 2025 designs loose in `archive/glms/`.


## Other models

Other informative models we ran but don't report as main results ([`scripts/univariate/glms/other_models/`](../fmri_analysis/scripts/univariate/glms/other_models/)). Group results are in `Group_Level_MixEff/other_models/` locally and on Engram.

| Model | What it is | What it shows |
|---|---|---|
| `model1_eplik_simplemodels` | `model1_eplik` with the simple-model likelihoods (only the deck and card values in the model) | replicates `model1_eplik`: `ep_lik` in the hippocampus (voxelwise), `ep-inc` weak |
| `model1_eplik_singlemodels` | `model1_eplik` with the previous paper's single-model likelihoods (`ep_single_fam`, `inc_single_bias`) | the earlier results; `ep-inc` is not interpretable (different scales) |
| `model1_oldnew_simple` | old vs. new choices only | the same map as `model1_eplik`'s `old-new` |
| `model3_value_no_interaction` | `model3_values` without the interaction and PE, with outcome at feedback | whether `qchose` and `oldval` depend on including the interaction and PE |
| `model3_values_outcome` | `model3_values` with outcome instead of PE at feedback | `qchose` weakens (PE at feedback is correlated with `qchose` at choice) |
| `model3_values_encrevt` | choice: old card value, the revT at which the old object was encoded, their product; `qchose`, outcome at feedback | behaviour predicts a negative `oldval × encrevt`; it is null. `encrevt` alone: hippocampal voxelwise p = .069 |
| `model4_encoding_simplemodels` | `model4_encoding` with the simple-model `ep_lik_enc` | same as `model4_encoding`: encoding terms null in the hippocampus |
| `model4_encoding_singlemodels` | `model4_encoding` with the previous paper's single-model `ep_lik_enc` (familiarity + card value) | `revtxep_lik_enc` hippocampal voxelwise p = .074; other encoding terms null |

`model1_eplik_singlemodels`, `model1_oldnew_simple` and `model3_value_no_interaction` were rerun 2026-12-09 with the 2026-12-08 EV fixes and randomise.


<!-- Run status (FSL pipeline). All runs downloaded 2026-12-10. Download command:
  bash fmri_analysis/scripts/univariate/sync_results.sh <local dir> <engram dir> <models>
Exploratory encoding variants (all null): results deleted everywhere 2026-12-10; designs, results summary and report
in archive/exploratory_encoding_20261210/.
Pre-fix copies of the three other_models reruns: deleted 2026-12-10.

-->
