"""Helper functions for neural_patterns.ipynb"""

import os, pickle
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import ttest_1samp
from scipy.spatial.distance import cdist
from sklearn.model_selection import cross_val_score, LeaveOneGroupOut, cross_val_predict
from sklearn.linear_model import LogisticRegression
from tqdm import tqdm

bids_dir = '/Volumes/shohamy-locker/chris/hybrid_mri_bids'
nibs_dir = f'{bids_dir}/derivatives/nibetaseries'

sub_conversion = pd.read_csv('./data/n31_subject_list.txt')
beh = pd.read_csv('./data/hybrid_data.csv')


def get_beh_data(sub_num):
    """behavioral data"""
    bids_sub_num = f'sub-hybrid{sub_num:02d}'
    orig_sub_id = sub_conversion.original[sub_conversion.bids == bids_sub_num].iloc[0]
    orig_sub_num = int(orig_sub_id[-2:])
    return beh[(beh.Sub==orig_sub_num) & (~pd.isna(beh.RT))].reset_index()


def get_all_roi_patterns(roi, dir=f"{bids_dir}/derivatives/nibetaseries"):
    with open(f"{dir}/{roi}_patterns_fsl.pkl", "rb") as f:
        out = pickle.load(f)
    return out


def compute_corrs(all_patterns, sub_num, trial_type, fisher_z=False, flatten = False):
    # correlate trials of type tt1 with trials of type tt2
    if trial_type == 'choice' or trial_type == 'fb':
        patterns = all_patterns[sub_num][trial_type]
        corrs = np.corrcoef(patterns)
    else: # correlate encoding feedback w each retrieval choice
        n_trials = all_patterns[sub_num]['choice'].shape[0]
        patterns_fb = all_patterns[sub_num]['fb']
        patterns_choice = all_patterns[sub_num]['choice']
        corrs = np.corrcoef(patterns_fb, patterns_choice)[:n_trials, n_trials:]
    if flatten:
        i,j = np.triu_indices_from(corrs,k=1)
        corrs = corrs[i,j]
        if fisher_z:
            corrs = np.arctanh(corrs)
        return i,j,corrs
    return corrs


def decode_reward(patterns, trial_type='fb'):
    acc = []
    for sub in range(1,32):
        sub_patterns = patterns[sub][trial_type]
        beh_data = get_beh_data(sub)
        runs = beh_data.Run.values
        if trial_type == 'fb':
            rewards = beh_data.Outcome.values.astype(str)
        elif trial_type == 'choice':
            rewards = beh_data[beh_data.OldT==1].ObjPP.values.astype(str)
            runs = runs[beh_data.OldT==1]
            sub_patterns = sub_patterns[beh_data.OldT==1]
        
        model=LogisticRegression(max_iter=1000)
        cv = LeaveOneGroupOut()
        scores = cross_val_score(model, sub_patterns, rewards, cv=cv, groups=runs, scoring='accuracy')
        acc.append(np.mean(scores))
    return acc


################# PLOTTING


def _p_stars(p):
    return '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else 'n.s.'


def double_decoding_plot(vmpfc_acc, hipp_acc, title='', dpi=300, save_path=None,
                         chance=1/6, ylim=(0, 0.35), yticks=(0, 0.1, 0.2, 0.3), color='#1f77b4',
                         show_subjects=True):
    """Bar plot of mean decoding accuracy with 95% CIs for vmPFC and hippocampus, styled
    to match rsa_coefficient_plot (same axes size, fonts, colors).

    Significance marks come from a one-sample t-test against chance.
    """
    from scipy.stats import ttest_1samp
    accs = [np.asarray(vmpfc_acc), np.asarray(hipp_acc)]
    xs = np.array([0, 1.3])
    means = np.array([a.mean() for a in accs])
    # 95% t-based CI across subjects; excludes chance exactly when the t-test p < .05
    from scipy.stats import t as t_dist
    cis = np.array([a.std(ddof=1) / np.sqrt(len(a)) * t_dist.ppf(0.975, len(a) - 1) for a in accs])
    ps = [ttest_1samp(a, chance).pvalue for a in accs]

    ax_w, ax_h, left, bottom, top = 1.6, 3.0, 1.15, 0.55, 0.85
    fig = plt.figure(figsize=(left + ax_w + 0.15, bottom + ax_h + top), dpi=dpi)
    ax = fig.add_axes([left / fig.get_figwidth(), bottom / fig.get_figheight(),
                       ax_w / fig.get_figwidth(), ax_h / fig.get_figheight()])

    ax.bar(xs, means, 0.75, color=color, alpha=0.85, edgecolor='black', linewidth=0.8, zorder=1)
    if show_subjects:
        rng = np.random.default_rng(0)
        for x, a in zip(xs, accs):
            ax.scatter(x + rng.uniform(-0.18, 0.18, len(a)), a, s=9, color='0.35', alpha=0.45,
                       linewidth=0, zorder=2)
    ax.errorbar(xs, means, cis, fmt='none', ecolor='black', capsize=4, lw=1.3, capthick=1.3, zorder=3)
    ax.axhline(chance, color='gray', linestyle='--', lw=1.2, zorder=0)

    pad = 0.03 * (ylim[1] - ylim[0])
    top_y = [max(m + e, a.max() if show_subjects else -np.inf) for m, e, a in zip(means, cis, accs)]
    for x, ty, p in zip(xs, top_y, ps):
        ax.text(x, ty + pad, _p_stars(p), ha='center', va='bottom', fontsize=16 if p < .05 else 11)

    ax.set_ylim(ylim[0], max(ylim[1], max(top_y) + 3 * pad))  # never clip subject dots/stars
    ax.set_yticks(yticks)
    ax.tick_params(axis='y', labelsize=11)
    ax.set_xlim(xs.min() - 0.65, xs.max() + 0.65)
    ax.set_xticks(xs, labels=['vmPFC', 'Hipp'], fontsize=15)
    ax.spines[['top', 'right']].set_visible(False)
    ax.set_ylabel('Decoding Accuracy', fontsize=14)
    ax.set_title(title, fontsize=16, pad=10)

    if save_path:
        plt.savefig(save_path, dpi=dpi, bbox_inches='tight')
    plt.show()
    return fig, ax


RSA_TITLES = {'fb': 'Value RSA During\nFeedback',
              'choice': 'Value RSA During\nOld Trial Choice',
              'ers': 'Encoding Feedback to\nRetrieval Choice RSA'}
RSA_COEFS = {'fb': ['value_diff'], 'choice': ['value_diff'], 'ers': ['enc_ret_match', 'value_diff']}
RSA_COEF_LABELS = {'value_diff': '|Value\nDifference|', 'enc_ret_match': 'Encoding-\nRetrieval\nMatch'}


def rsa_coefficient_plot(results, analysis_label, save_path=None, ylim=(-0.025, 0.045),
                         yticks=(-0.02, -0.01, 0, 0.01, 0.02, 0.03, 0.04), color='#1f77b4', dpi=300,
                         **kwargs):
    """Bar plot of RSA regression coefficients with 95% CIs for vmPFC and hippocampus.

    CIs are estimate +/- t_crit(df) * SE, using each coefficient's df from the
    model test (exported by rmodels.R), so a CI excludes 0 exactly when p < .05.

    results: data/rmodels_results.csv (roi, analysis, coefficient, estimate, se, df, t_value, p_value).
    All three analyses share ylim and the same axes height (in inches), so the
    saved figures line up on a common y-scale when placed side by side.
    """
    res = results[results['analysis'] == analysis_label]
    coefs = RSA_COEFS[analysis_label]
    rois = [('vmpfc', 'vmPFC'), ('hipp', 'Hipp')]

    xs, ys, es, ps, groups = [], [], [], [], []
    x = 0.0
    for roi, roi_name in rois:
        start = x
        for c in coefs:
            row = res[(res.roi == roi) & (res.coefficient == c)].iloc[0]
            from scipy.stats import t as t_dist
            half = t_dist.ppf(0.975, row.df) * row.se
            xs.append(x); ys.append(row.estimate); es.append(half); ps.append(row.p_value)
            x += 1
        groups.append(((start + x - 1) / 2, roi_name))
        x += 0.5 if len(coefs) > 1 else 0.3
    xs, ys, es = np.array(xs), np.array(ys), np.array(es)

    # fixed axes size in inches so all three plots share the same vertical scale
    ax_w = 1.6 * len(xs) / 2 * (1.25 if len(coefs) > 1 else 1)
    ax_h, left, bottom, top = 3.0, 1.15, 1.1 if len(coefs) > 1 else 0.55, 0.85
    fig = plt.figure(figsize=(left + ax_w + 0.15, bottom + ax_h + top), dpi=dpi)
    ax = fig.add_axes([left / fig.get_figwidth(), bottom / fig.get_figheight(),
                       ax_w / fig.get_figwidth(), ax_h / fig.get_figheight()])

    ax.bar(xs, ys, 0.75, color=color, alpha=0.85, edgecolor='black', linewidth=0.8)
    ax.errorbar(xs, ys, es, fmt='none', ecolor='black', capsize=4, lw=1.3, capthick=1.3)
    ax.axhline(0, color='black', lw=0.8)

    pad = 0.04 * (ylim[1] - ylim[0])
    for xi, yi, ei, pi in zip(xs, ys, es, ps):
        up = yi >= 0
        ax.text(xi, yi + ei + pad if up else yi - ei - pad, _p_stars(pi), ha='center',
                va='bottom' if up else 'top', fontsize=16 if pi < .05 else 11)

    ax.set_ylim(ylim)
    ax.set_yticks(yticks)
    ax.tick_params(axis='y', labelsize=11)
    ax.set_xlim(xs.min() - 0.65, xs.max() + 0.65)
    if len(coefs) > 1:
        ax.set_xticks(xs, labels=[RSA_COEF_LABELS[c] for _ in rois for c in coefs], fontsize=10)
        for gx, name in groups:
            ax.text(gx, -0.23, name, transform=ax.get_xaxis_transform(), ha='center', va='top', fontsize=15)
    else:
        ax.set_xticks([g[0] for g in groups], labels=[g[1] for g in groups], fontsize=15)
    ax.spines[['top', 'right']].set_visible(False)
    ax.set_ylabel('Coefficient Estimate', fontsize=14)
    ax.set_title(kwargs.get('title', RSA_TITLES[analysis_label]), fontsize=16, pad=10)

    if save_path:
        plt.savefig(save_path, dpi=dpi, bbox_inches='tight')
    plt.show()
    return fig, ax


######## for permutation testing


# from sklearn.metrics.pairwise import cosine_similarity
# def rsa_value_models(patterns, trial_type, n_perm=1000):
#     """Compute within-value correlation and compare to null from within-subject permutation, 
#     return group mean and null dist. Permutes trial labels, only across-run correlations included."""

#     subj_data = []  # store neural RDM, model values, and info for permutations
#     group_corrs = []  # Fisher z-transformed Spearman rho per subject

#     for subj in range(1, 32):
#         beh_data = get_beh_data(subj)
#         if trial_type == 'fb':
#             mask = beh_data.OldT == 0
#             vals = beh_data[mask].Outcome.values
#         elif trial_type == 'choice':
#             mask = beh_data.OldT == 1
#             vals = beh_data[mask].ObjPP.values
#         elif trial_type == 'choice_new':
#             trial_type = 'choice'
#             mask = beh_data.OldT == 0
#             vals = beh_data[mask].Outcome.values
#         runs = beh_data.Run.values[mask]

#         X = patterns[subj][trial_type][mask]
#         triu_idx = np.triu_indices(len(X), k=1)
#         across_run_mask = runs[triu_idx[0]] != runs[triu_idx[1]]

#         # neural RDM (pairwise dissimilarities)
#         neural_rdm_upper = (1 - np.corrcoef(X, rowvar=True))[triu_idx][across_run_mask]
#         # compute model RDM (pairwise differences)
#         model_rdm_upper = np.abs(vals[:, None] - vals[None, :])[triu_idx][across_run_mask]

#         r = np.corrcoef(neural_rdm_upper, model_rdm_upper)[0, 1]
#         group_corrs.append(np.arctanh(r))  # Fisher z-transform
#         subj_data.append((neural_rdm_upper, vals, triu_idx, across_run_mask))

#     # null distribution via trial-label permutation
#     group_null = []
#     for _ in tqdm(range(n_perm)):
#         subj_nulls = []
#         for neural_rdm_upper, vals, triu_idx, across_run_mask in subj_data:
#             # permute value labels and recompute model RDM
#             vals_perm = np.random.permutation(vals)
#             model_rdm_perm = np.abs(vals_perm[:, None] - vals_perm[None, :])[triu_idx][across_run_mask]
#             r_perm = np.corrcoef(neural_rdm_upper, model_rdm_perm)[0, 1]
#             subj_nulls.append(np.arctanh(r_perm))

#         # now we need to boostrap (sample with replacement) the subject null values to account for subject variability
#         # subj_nulls = np.random.choice(subj_nulls, replace=True)
#         group_null.append(np.mean(subj_nulls))  # group-level mean of the boostrapped sample

#     print(f"Permutation test p = {np.mean(group_null > np.mean(group_corrs))}")
#     return group_corrs, group_null


# def rsa_value_models_OLD(patterns, trial_type, n_perm=1000):
#     """Compute within-value correlation and compare to subject-specific permuted null, return subject z-scores"""
#     z_scores = []

#     for subj in tqdm(range(1,32)):

#         beh_data = get_beh_data(subj)
#         if trial_type == 'fb':
#             mask = beh_data.OldT==0
#             y = beh_data[mask].Outcome.values # scalar reward values
#         elif trial_type == 'choice':
#             mask = beh_data.OldT==1 # old choices
#             y = beh_data[mask].ObjPP.values # scalar reward values
#         X = patterns[subj][trial_type][mask]

#         neural_rdm = 1 - np.corrcoef(X)
#         # model_rdm = (y[:, None] != y[None, :]).astype(float)
#         model_rdm = np.abs(y[:, None] - y[None, :]) # model is scalar difference in reward

#         # Vectorize upper triangle
#         triu_idx = np.triu_indices_from(neural_rdm, k=1)
#         neural_vec = neural_rdm[triu_idx]
#         model_vec = model_rdm[triu_idx]

#         # Observed correlations
#         rho_obs = spearmanr(neural_vec, model_vec).correlation

#         # Null distributions
#         rhos_null = []
#         for _ in range(n_perm):
#             y_shuff = np.random.permutation(y)
#             model_rdm_shuff = np.abs(y_shuff[:, None] - y_shuff[None, :])
#             rhos_null.append(spearmanr(neural_vec, model_rdm_shuff[triu_idx]).correlation)

#         # Compute z-scores
#         z = (rho_obs - np.mean(rhos_null)) / np.std(rhos_null)
#         z_scores.append(z)

#     return np.array(z_scores)


# def ers_z_scores_OLD(patterns, type='fb_to_choice', n_iter=1000):
#     """fb to choice ers helper"""
#     ers_z_scores = []
#     for sub_num in range(1,32):
#         corr_matrix = compute_corrs(patterns, sub_num, type)
#         encoding_indices, retrieval_indices, values = get_encoding_retrieval_indices(sub_num, return_values=True)
#         mean_corr = np.mean(corr_matrix[encoding_indices,retrieval_indices])
#         perm_corrs = []
#         for _ in range(n_iter):
#             permuted_retrieval = permute_retrieval_indices(encoding_indices, retrieval_indices, values_to_match = values)
#             perm_corrs.append( np.mean(corr_matrix[encoding_indices,permuted_retrieval]) )
#         z = (mean_corr - np.mean(perm_corrs)) / np.std(perm_corrs, ddof=1)
#         ers_z_scores.append(z)

#     return ers_z_scores


