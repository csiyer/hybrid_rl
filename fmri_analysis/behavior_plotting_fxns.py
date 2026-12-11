# helper plotting functions for behavior.ipynb

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from scipy.stats import linregress
from scipy.stats import t as t_dist
import matplotlib.pyplot as plt
import seaborn as sns


def logistic(x, L, x0, k):
    return L / (1 + np.exp(-k * (x - x0)))

def fit_logistic(x,y):
    popt, _ = curve_fit(logistic, x, y, p0=[1, np.mean(x), 1], maxfev=10000)
    x_fit = np.linspace(min(x), max(x), 100)
    y_fit = logistic(x_fit, *popt)
    return x_fit, y_fit


def subject_mean_ci(data, x_col, y_col):
    """Per-bin mean and within-subject 95% CI (Cousineau-Morey).

    1. average y within each subject at each x (subjects are the unit)
    2. Cousineau normalization: subtract each subject's mean across bins, add back
       the grand mean, which removes between-subject baseline differences
    3. CI = t(n-1) * SEM of the normalized values * sqrt(J / (J - 1)) (Morey
       correction), with n = subjects in that bin and J = number of bins

    The plotted mean is the plain mean of subject means. These bands match the
    within-subject tests of the mixed models; they are not meant for comparing a
    single point to a fixed value such as chance.
    """
    sub_means = data.groupby(['Sub', x_col], observed=True)[y_col].mean().reset_index()
    sub_means = sub_means.dropna(subset=[y_col])
    subject_level = sub_means.groupby('Sub')[y_col].transform('mean')
    sub_means['norm'] = sub_means[y_col] - subject_level + sub_means[y_col].mean()

    out = sub_means.groupby(x_col, observed=True).agg(
        mean=(y_col, 'mean'), norm_sem=('norm', 'sem'), count=(y_col, 'count')).reset_index()
    n_bins = len(out)
    morey = np.sqrt(n_bins / (n_bins - 1)) if n_bins > 1 else np.nan
    out['ci'] = out['norm_sem'] * morey * t_dist.ppf(0.975, out['count'] - 1)
    return out


def episodic_incremental(data, x_cols, y_cols, x_texts, y_texts, logistic_fit=False, shaded=None, ylim=None, subtitles = ['','',''], title='',**kwargs):
    n_plots = len(x_cols)
    axs = kwargs.get('axs')
    show = axs is None
    if show:
        fig,axs = plt.subplots(1,n_plots, figsize=(n_plots*4,4), dpi=300)
        fig.suptitle(title,fontsize=18)
    if 'data2' in kwargs:
        data_arr = [data.copy(), kwargs['data2'].copy()]
    else: 
        data_arr = [data.copy(), data.copy()]

    for i,(data, ax,x_col,y_col,x_text,y_text,subtitle) in enumerate(zip(data_arr,axs,x_cols,y_cols,x_texts,y_texts,subtitles)):
        # bin if necessary
        if len(data[x_col].unique()) > 20:
            data[x_col] = pd.qcut(data[x_col], q=6, duplicates='drop')
            # replace intervals with midpoints
            data[x_col] = data[x_col].apply(lambda x: x.mid).to_numpy()

        group_data = data.groupby(["Sub", x_col],observed=True)[y_col].mean().reset_index()  # for subject lines
        mean_data = subject_mean_ci(data, x_col, y_col)
        ax.hlines(y=0.5, xmin=mean_data[x_col].min(), xmax=mean_data[x_col].max(), linestyle='--',color='gray',linewidth=3, label='chance')
        ax.plot(mean_data[x_col].values, mean_data['mean'], color='black', linewidth=5)
        if shaded:
            # shaded 95% CI instead of subject lines
            ax.fill_between(mean_data[x_col],mean_data['mean']-mean_data['ci'], mean_data['mean']+mean_data['ci'],alpha=0.5)
        else:
            # plot subject data
            for sub in group_data["Sub"].unique():
                sub_data = group_data[group_data["Sub"] == sub]
                x = sub_data[x_col].values
                y = sub_data[y_col].values
                x = x[~np.isnan(y)]
                y = y[~np.isnan(y)]
                if logistic_fit:
                    # x_mean_fit, y_mean_fit = fit_logistic(x = mean_data[x_col].values, y = mean_data[y_col].values)
                    # ax.plot(x_mean_fit, y_mean_fit, color='black', linewidth=5)
                    x_fit, y_fit = fit_logistic(x,y)
                    ax.plot(x_fit, y_fit, alpha=0.2)
                else:
                    ax.plot(x, y, alpha=0.2)
        
        ax.set_title(subtitle, fontsize=24)
        ax.set_xlabel(x_text, fontsize=18)
        ax.set_ylabel(y_text, fontsize=18)
        ax.set_yticks([0,0.2,0.4,0.6,0.8, 1])
        if kwargs.get('square'):
            ax.set_box_aspect(1)
        if ylim:
            ax.set_ylim(ylim)
            ticks = [i for i in [0,0.2,0.4,0.6,0.8, 1] if i >= ylim[0] and i <= ylim[1]]
            ax.set_yticks(ticks)
        if i == n_plots-1:
            ax.legend(loc='lower right')
        # ax.grid(True)

    if show:
        plt.tight_layout()
        if kwargs.get('save_path'):
            plt.savefig(kwargs['save_path'], dpi=300, bbox_inches='tight')
        plt.show()


def rt_plot(data, x_cols, x_texts, nbins=11, subtitles = ['','',''], title='', save_path=None):
    data = data[~pd.isna(data.RT)].copy()
    fig,axs = plt.subplots(1,2, figsize=(4,3),sharey=True,dpi=300)
    fig.suptitle(title,fontsize=14)

    for i,(ax,x_col,x_text,subtitle) in enumerate(zip(axs,x_cols,x_texts,subtitles)):
        # bin if necessary
        if len(data[x_col].unique()) > 25:
            data[x_col] = pd.qcut(data[x_col], q=nbins, duplicates='drop')
            # replace intervals with midpoints
            data[x_col] = data[x_col].apply(lambda x: x.mid)

        # plot mean
        group_data = subject_mean_ci(data, x_col, 'RT')
        ax.plot(group_data[x_col], group_data['mean'], linestyle='-', color='black', linewidth=4)
        # 95% CI across subjects
        ax.fill_between(group_data[x_col],
                        group_data['mean'] + group_data['ci'],
                        group_data['mean'] - group_data['ci'],
                        alpha=0.5)

        ax.set_ylim(700,950)
        if i==0:
            ax.set_ylabel('Response Time (ms)', fontsize=12)
            ax.set_xticks([0,0.5,1.0])
            # ax.set_xticklabels([])
        else:
            ax.set_xticks([-0.8,0,0.8])
        ax.set_title(subtitle, fontsize=12)
        ax.set_xlabel(x_text, fontsize=12)
        ax.grid(True)

    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.show()


def encoding_plot(data, x_cols, x_texts,nbins=11,subtitles = ['',''], title='', save_path=None):
    data = data.copy()
    fig,axs = plt.subplots(1,3, figsize=(8,3),dpi=300)
    fig.suptitle(title, fontsize=16)

    for i,(ax,x_col,x_text,subtitle) in enumerate(zip(axs,x_cols,x_texts,subtitles)):
        # bin if necessary
        if len(data[x_col].unique()) > 25:
            data[x_col] = pd.qcut(data[x_col], q=nbins, duplicates='drop')
            # replace intervals with midpoints
            data[x_col] = data[x_col].apply(lambda x: x.mid)

        # plot mean
        group_data = subject_mean_ci(data, x_col, 'OptObj')
        ax.plot(group_data[x_col], group_data['mean'], linestyle='-', color='black', linewidth=4)
        # 95% CI across subjects
        ax.fill_between(group_data[x_col],
                        group_data['mean'] + group_data['ci'],
                        group_data['mean'] - group_data['ci'],
                        alpha=0.5)

        # ax.set_ylim(700,950)
        if i==0:
            ax.set_ylabel('Probability of \nMemory-Consistent \nChoice at Retrieval', fontsize=14)
        if x_col=='PE_enc':
            ax.set_ylim(0.45,0.71)
            ax.set_yticks([0.5,0.6,0.7])
            # ax.set_xticks([0.2,0.4,0.6,0.8])
        elif x_col=='Q_chosen_enc':
            ax.set_ylim(0.45,0.71)
            ax.set_yticks([0.5,0.6,0.7])
            ax.set_xticks([0.2,0.4,0.6,0.8])
        elif x_col=='RevT_enc':
            ax.set_ylim(0.35,0.65)
            ax.set_xticks([0,10,20])
            ax.set_yticks([0.4,0.5,0.6])

        # ax.set_xticks([0,0.5,1.0])
        # ax.set_xticks([-1,-0.5,0,0.5,1])
        ax.set_title(subtitle, fontsize=18)
        ax.set_xlabel(x_text, fontsize=14)
        ax.grid(True)

    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.show()


# The ITI columns (iti_fromfb, iti_fromchoice) are written into data/hybrid_data.csv once by
# scripts/misc/add_isi_to_hybrid_data.py; analysis code only reads them.

################ interaction (marginal effect) plots -- python port of R's interplot ################

def load_coefs(path):
    """Read fixed effects + vcov saved by save_coefs() in rmodels.R."""
    df = pd.read_csv(path).set_index('term')
    fe = df['estimate']
    vcov = df.drop(columns='estimate').loc[fe.index, fe.index]
    return fe, vcov


def marginal_effect(fe, vcov, x, z, z_grid):
    """Effect of x conditional on z: b_x + b_xz * z, with 95% Wald CI.
    (interplot uses arm::sim draws for the CI; this analytic version matches it
    up to simulation noise.)"""
    from scipy.stats import norm
    xz = f'{x}:{z}' if f'{x}:{z}' in fe.index else f'{z}:{x}'
    est = fe[x] + fe[xz] * z_grid
    se = np.sqrt(vcov.loc[x, x] + z_grid**2 * vcov.loc[xz, xz] + 2 * z_grid * vcov.loc[x, xz])
    crit = norm.ppf(0.975)
    return est, est - crit * se, est + crit * se


def interaction_plot(fe, vcov, x, z, z_grid, x_axis=None, title='', xlabel='', ylabel='',
                     color='#1f77b4', ax=None, size=4):
    """Square marginal-effect plot of x across levels of z (like interplot).
    x_axis: values to plot on the x-axis (e.g. uncentered z); defaults to z_grid."""
    est, lo, hi = marginal_effect(fe, vcov, x, z, z_grid)
    x_axis = z_grid if x_axis is None else x_axis
    show = ax is None
    if ax is None:
        fig, ax = plt.subplots(figsize=(size, size), dpi=300)
    ax.fill_between(x_axis, lo, hi, color=color, alpha=0.5, linewidth=0)
    ax.plot(x_axis, est, color='black', linewidth=5)
    ax.set_box_aspect(1)
    ax.set_title(title, fontsize=24)
    ax.set_xlabel(xlabel, fontsize=18)
    ax.set_ylabel(ylabel, fontsize=18)
    if show:
        plt.tight_layout()
        plt.show()
    return ax
