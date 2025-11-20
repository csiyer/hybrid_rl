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


def get_dist_matrix(all_patterns, sub_num, trial_type):
    if trial_type in ['choice', 'fb']:
        patterns = all_patterns[sub_num][trial_type]
        return cdist(patterns, patterns, metric='euclidean')
    else:
        patterns_choice = all_patterns[sub_num]['choice']
        patterns_fb = all_patterns[sub_num]['fb']
        return cdist(patterns_choice, patterns_fb, metric='euclidean') # mat[i,j] gives distance from CHOICE[i] to FB[j]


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

def simple_violin(x1, x2=[], NODATA=False, **kwargs):
    figsize = kwargs['figsize'] if 'figsize' in kwargs else (6,4)
    dpi = kwargs['dpi'] if 'dpi' in kwargs else None 
    if NODATA:
        alpha_point, alpha_violin = 0,0
    else:
        alpha_point, alpha_violin = 0.5, 0.4
    plt.figure(figsize=figsize, dpi=dpi)
    plt.title(kwargs.get('title'), fontsize=20)
    plt.scatter(np.zeros_like(x1), x1, color="gray",alpha=alpha_point,linewidths=1,edgecolors='black')
    if len(x2) > 0:
        plt.scatter(np.ones_like(x2), x2, color="gray",alpha=alpha_point,linewidths=1,edgecolors='black')
        sns.violinplot([x1,x2], color='blue', inner=None, linewidth=1, linecolor='blue',alpha = alpha_violin)
        plt.xticks([0, 1], [kwargs['x1_label'], kwargs['x2_label'] ] )
    else:
        sns.violinplot(x1, color='blue', inner=None, linewidth=1, linecolor='blue',alpha = alpha_violin)        
        # plt.xticks([0, 1], [kwargs['x1_label'], kwargs['x2_label'] ] )
    
    plt.xlabel(kwargs.get('xlabel'), fontsize=18)
    plt.xlim(kwargs.get('xlim'))
    plt.xticks(kwargs.get('xticks'))
    plt.ylabel(kwargs.get('ylabel'), fontsize=14)
    plt.ylim(kwargs.get('ylim'))
    plt.yticks(kwargs.get('yticks'))
    if 'stars' in kwargs:
        for sx,sy in kwargs['stars']:
            plt.text(sx,sy,'*',fontsize=20)
    xmin, xmax = plt.xlim()
    if 'chancelabel' in kwargs:
        plt.hlines(y=0, xmin=xmin, xmax=xmax, color='gray', linewidth=2, linestyles='--', label=kwargs['chancelabel'])
    if 'legend' in kwargs: plt.legend(loc='lower right')
    # ax = plt.gca()  # get current Axes
    # ax.spines['top'].set_visible(False)
    # ax.spines['right'].set_visible(False)
    plt.show()


def null_violin(data_dict, ONLYNULL=False, **kwargs):
    n = len(data_dict.keys())
    plt.figure(figsize=kwargs.get('figsize', (n*4-2, 4)), dpi=kwargs.get('dpi', None))
    for i,roidata in enumerate(data_dict.values()):
        # plot null distribution i ngray
        sns.violinplot(x=i, y=roidata['null'], color='lightgray', inner=None, linewidth=0, label='permuted null' if i==0 else None)
        plt.hlines(y=np.percentile(roidata['null'], 95), xmin=i-0.35, xmax=i+0.35,
                    color='darkgray', linestyle='--', linewidth=1.5, label=f'95th percentile' if i==0 else None)
        if not ONLYNULL:
            plt.errorbar(x=i, y=np.mean(roidata['true']),
                     fmt='o', markersize=14, color=kwargs.get('color', 'royalblue'), capsize=6,
                     elinewidth=2)
    plt.title(kwargs.get('title', ''), fontsize=20)
    plt.xticks(np.arange(n), labels=kwargs.get('xticklabels', list(data_dict.keys())), fontsize=16)
    plt.ylabel(kwargs.get('ylabel', ''), fontsize=16)
    if 'ylim' in kwargs: plt.ylim(kwargs['ylim'])
    if 'yticks' in kwargs: plt.yticks(kwargs['yticks'])
    if 'legend' in kwargs and kwargs['legend']:
        plt.legend(loc='lower right')
    plt.tight_layout()
    plt.show()


def null_violin_single(true_data, null_data, PLOTDATA=True, **kwargs):
    figsize = kwargs.get('figsize', (5, 4))
    dpi = kwargs.get('dpi', None)
    
    plt.figure(figsize=figsize, dpi=dpi)
    plt.title(kwargs.get('title', ''), fontsize=20)
    # plot null distribution in gray
    sns.violinplot(y=null_data, color='lightgray', inner=None, linewidth=0, label='permuted null')
    plt.axhline(y=np.percentile(null_data, 95), color='darkgray', linestyle='--', linewidth=1.5, label=f'95th percentile')
    if PLOTDATA:
        plt.errorbar(x=0, y=np.mean(true_data),
                     fmt='o', markersize=14, color=kwargs.get('color', 'royalblue'), capsize=6,
                     elinewidth=2, label=kwargs.get('legend_label', None)
        )
    plt.ylabel(kwargs.get('ylabel', ''), fontsize=14)
    plt.xlabel(kwargs.get('xlabel', ''), fontsize=14)
    plt.xticks(kwargs.get('xticks', []))
    if 'xlim' in kwargs: plt.ylim(kwargs['xlim'])
    if 'ylim' in kwargs: plt.ylim(kwargs['ylim'])
    if 'yticks' in kwargs: plt.yticks(kwargs['yticks'])
    if 'legend' in kwargs and kwargs['legend']:
        plt.legend(loc='lower right')
    plt.tight_layout()
    plt.show()


def simple_bar(x1, x2, **kwargs):
    plt.figure(figsize=kwargs.get('figsize',(6,4)))
    plt.title(kwargs.get('title', None))
    # sns.violinplot([x1,x2], palette=['blue','orange'], inner=None, linewidth=1, alpha = 0.5)
    plt.bar([0, 1], [np.mean(x1), np.mean(x2)], color=['blue', 'orange'], alpha=0.6)
    for i in range(len(x1)):
        plt.plot([0, 1], [x1[i], x2[i]], color='gray', alpha=0.5)
    plt.scatter(np.zeros_like(x1), x1, color="blue", label=kwargs['x1_label'], alpha=0.7, edgecolor="black")
    plt.scatter(np.ones_like(x2), x2, color="orange", label=kwargs['x2_label'], alpha=0.7, edgecolor="black")
    plt.xticks([0, 1], [kwargs['x1_label'], kwargs['x2_label'] ] )
    if 'xlabel' in kwargs: plt.xlabel(kwargs['xlabel'])
    if 'ylabel' in kwargs: plt.ylabel(kwargs['ylabel'])
    if 'xlim' in kwargs: plt.xlim(kwargs['xlim'])
    if 'ylim' in kwargs: plt.ylim(kwargs['ylim'])
    if 'yticks' in kwargs: plt.yticks(kwargs['yticks'])
    # if 'yticklabels' in kwargs: plt.yticklabels(kwargs['yticklabels'])
    if 'legend' in kwargs: plt.legend()
    # plt.grid(True)
    plt.show()


def double_bar(x_arr,labels_arr,**kwargs):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True, sharex=True)
    if 'title' in kwargs:
        fig.suptitle(kwargs['title'])
    for i,ax in enumerate(axes):
        x1,x2 = x_arr[i*2], x_arr[i*2+1]
        label1, label2 = labels_arr[i*2], labels_arr[i*2+1]
        if 'ax_titles' in kwargs:
            ax.set_title(kwargs['ax_titles'][i])
        ax.bar([0, 1], [np.mean(x1), np.mean(x2)], color=['blue', 'orange'], alpha=0.5)
        for j in range(len(x1)):
            ax.plot([0, 1], [x1[j], x2[j]], color='gray', alpha=0.5)
        ax.scatter(np.zeros_like(x1), x1, color="blue", label=label1, alpha=0.7, edgecolor="black")
        ax.scatter(np.ones_like(x2), x2, color="orange", label=label2, alpha=0.7, edgecolor="black")
        ax.set_xticks([0, 1])
        ax.set_xticklabels([label1, label2])
        if 'xlabel' in kwargs: ax.set_xlabel(kwargs['xlabel'])
        if 'xlim' in kwargs: ax.set_xlim(kwargs['xlim'])
        # if 'ylabel' in kwargs: ax.set_ylabel(kwargs['ylabel'])
        if 'ylim' in kwargs: ax.set_ylim(kwargs['ylim'])
        if 'yticks' in kwargs: ax.set_yticks(kwargs['yticks'])
        # if 'legend' in kwargs and kwargs['legend']: ax.legend()
    if 'ylabel' in kwargs: plt.ylabel(kwargs['ylabel'])
    # if 'yticklabels' in kwargs: plt.yticklabels(kwargs['yticklabels'])
    if 'legend' in kwargs: plt.legend()
    plt.tight_layout()
    plt.show()


def simple_plot(arr,x=None,xlabel='',ylabel='',title=''):
    if not x:
        x = np.arange(len(arr))
    means = [np.mean(a) for a in arr]
    std = [np.std(a) for a in arr]
    plt.figure(figsize=(8, 5))
    plt.plot(x, means, color='b', linewidth=0.5)
    plt.errorbar(x, means, yerr=std, fmt='o', capsize=5, color='b')
    plt.xticks(x, labels=np.array(x).astype(str))
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.title(title)
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.show()


def plot_enc_kernel(arr1, arr2=None, label1='', label2='',
                    xlabel="Distance from encoding trial (choice)",
                    ylabel="Pattern similarity to retrieval choice",
                    title=""):
    # for each timepoint relative to encoding trial, plot across-subject mean pattern similarity
    n_subs = len(arr1)
    arr1_means = np.mean(arr1, axis=0)
    arr1_errors = np.std(arr1, axis=0) / np.sqrt(n_subs)  # Standard Error of the Mean (SEM)
    x = np.arange(len(arr1_means)) - len(arr1_means) // 2
    plt.figure(figsize=(5, 5))
    plt.plot(x, arr1_means, '-o', linewidth=4, markersize=6, markeredgecolor='black')
    plt.fill_between(x, arr1_means+arr1_errors, arr1_means-arr1_errors, color='gray',alpha=0.5)

    if arr2:
        arr2_means = np.mean(arr2, axis=0)
        arr2_errors = np.std(arr2, axis=0) / np.sqrt(n_subs)  # Standard Error of the Mean (SEM)
        plt.plot(x, arr2_means, '-o', color='orange', linewidth=4, markersize=6, markeredgecolor='black')
        plt.fill_between(x, arr2_means+arr2_errors, arr2_means-arr2_errors, color='gray',alpha=0.5)
        # plt.errorbar(x, arr2_means, yerr=arr2_errors, fmt='o', capsize=5, label=label2, color='orange')
        plt.legend()
    plt.xticks(x, labels=x.astype(str))
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.title(title)
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.show()

def plot_enc_kernel_double(arr1, arr2, dpi=100,show_errors=True,
                           second_arr1=None, second_arr2=None,
                           labels=['',''], titles=['',''], xlabels=['',''],figtitle="",
                           ylabel='Pattern Similarity', vertical=False, NODATA=False):
    # for each timepoint relative to encoding trial, plot across-subject mean pattern similarity
    alpha,alpha_err=(0,0) if NODATA else (1,0.5)
    n_subs = len(arr1)
    if vertical:
        fig,ax = plt.subplots(2,1, sharey=True, figsize=(4,5),dpi=dpi)
        ylabel='                              Pattern Similarity'
    else:
        fig,ax = plt.subplots(1,2, sharex=True,figsize=(8.5,4),dpi=dpi)
    fig.suptitle(figtitle,fontsize=20)

    for i,(arr,second_arr,xlabel,title) in enumerate(zip([arr1, arr2],[second_arr1,second_arr2],xlabels,titles)):
        means = np.mean(arr, axis=0)
        x = np.arange(len(means)) - len(means) // 2
        ax[i].plot(x, means, '-o', linewidth=4, markersize=6, markeredgecolor='black', label=labels[0], alpha=alpha)

        if show_errors:
            errors = np.std(arr, axis=0) / np.sqrt(n_subs)  # Standard Error of the Mean (SEM)
            ax[i].fill_between(x, means+errors, means-errors, color='gray',alpha=alpha_err)

        if second_arr:
            ax[i].plot(x, np.mean(second_arr,axis=0), '-o', color='orange',linewidth=4, markersize=6, markeredgecolor='black', label=labels[1])

        ax[i].vlines(x=0,ymin=-0.015,ymax=0.025, color='gray',linestyle='--',linewidth=3,alpha=0.5)
        ax[i].set_xticks(x, labels=x.astype(str))
        ax[i].set_xlabel(xlabel, fontsize=14)
        ax[i].set_title(title, fontsize=14)
        ax[i].grid(True, linestyle="--", alpha=0.5)
        # ax[i].set_ylim(-0.015,0.025)
        if (i==1 and vertical) or (i==0 and not vertical):
            ax[i].set_ylabel(ylabel, fontsize=16)
            # ax[i].legend(loc='upper left')
    
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()
    plt.show()


def plot_ers_delay(delay_dict, title, xlabel):
    # for each timepoint relative to encoding trial, plot across-subject mean pattern similarity
    keys = sorted(delay_dict.keys())
    means = [np.mean(delay_dict[k]) for k in keys]
    errors = [np.std(delay_dict[k])/np.sqrt(31) for k in keys]
    x = [int(k) for k in keys]
    plt.figure(figsize=(8, 5))
    plt.plot(x, means, color='b', linewidth=0.5)
    plt.errorbar(x, means, yerr=errors, fmt='o', capsize=5, label='Enc-ret pairs', color='b')
    # plt.plot(x, arr2_means, color='orange', linewidth=0.5)
    # plt.errorbar(x, arr2_means, yerr=arr2_errors, fmt='o', capsize=5, label=label2, color='orange')
    plt.xticks(x, labels=keys)
    plt.xlabel(xlabel)
    plt.ylabel("Pattern similarity")
    plt.title(title)
    # plt.legend()
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.show()

def plot_revt_ps(dict1, dict2=None, title='', xlabel=''):
    # for each timepoint relative to encoding trial, plot across-subject mean pattern similarity
    keys = sorted(dict1.keys())
    x = [int(k) for k in keys]
    means1 = [np.mean(dict1[k]) for k in keys]
    errors1 = [np.std(dict1[k])/np.sqrt(31) for k in keys]

    plt.figure(figsize=(8, 5))
    plt.plot(x, means1, color='b', linewidth=0.5, label='optimal memory')
    plt.errorbar(x, means1, yerr=errors1, fmt='o', capsize=5, color='b')

    if dict2:
        means2 = [np.mean(dict2[k]) for k in keys]
        errors2 = [np.std(dict2[k])/np.sqrt(31) for k in keys]
        plt.plot(x, means2, color='orange', linewidth=0.5,  label='nonoptimal memory')
        plt.errorbar(x, means2, yerr=errors2, fmt='o', capsize=5, color='orange')
    
    plt.xticks(x, labels=keys)
    plt.xlabel(xlabel)
    plt.ylabel("Pattern similarity")
    plt.title(title)
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.show()


def heatmap_grid(mats, title=''):
    fig, axes = plt.subplots(nrows=6, ncols=6, figsize=(15, 15))
    axes = axes.flatten()  # Flatten to iterate easily
    for i,mat in enumerate(mats):
        ax = axes[i]
        sns.heatmap(mat, cmap="coolwarm", center=0, ax=ax, cbar=False)
        # ax.set_title(f"sub {i+1}")
        ax.set_xticks([])  # Remove x-ticks for clarity
        ax.set_yticks([])  # Remove y-ticks for clarity
    for ax in axes[len(mats):]:
        ax.axis("off")
    plt.suptitle(title, fontsize=16)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.show()


def double_decoding_plot(vmpfc_acc, hipp_acc, title='', dpi=None,stars=False, save_path=None):
    
    plt.figure(figsize=(2.7,3.5),dpi=dpi)
    plt.title(title, fontsize=14)

    plt.bar(0,np.mean(vmpfc_acc), color='blue',alpha=0.4, edgecolor='blue',linewidth=2)
    plt.errorbar(x=0, y=np.mean(vmpfc_acc), yerr=np.std(vmpfc_acc)/np.sqrt(len(vmpfc_acc)), color='black', capsize=10, linewidth=2, markeredgewidth=2)
    jitter = (np.random.rand(len(vmpfc_acc))-0.5)/5
    plt.scatter(np.zeros(len(vmpfc_acc))+jitter, vmpfc_acc, color='gray',linewidth=0,  alpha=0.5)
    
    plt.bar(1,np.mean(hipp_acc), color='blue',alpha=0.4,edgecolor='blue',linewidth=2)
    plt.errorbar(x=1, y=np.mean(hipp_acc), yerr=np.std(hipp_acc)/np.sqrt(len(hipp_acc)), color='black', capsize=10, linewidth=2, markeredgewidth=2)
    plt.scatter(np.ones(len(hipp_acc))+jitter, hipp_acc, color='gray', linewidth=0, alpha=0.5)

    if stars:
        plt.text(-0.05,0.3,'*',fontsize=20)
        plt.text(0.95,0.3,'*',fontsize=20)
    
    plt.hlines(y=1/6, xmin=-0.7, xmax=1.7, linestyle='--', linewidth=1.5, color='gray')
    plt.xlim(-0.7,1.7)
    plt.ylim(0,0.4)
    plt.xticks([0,1],labels=['vmPFC','hippocampus'])
    plt.yticks([0,0.1,0.2,0.3,0.4])
    plt.ylabel('Decoding accuracy')
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    plt.show()



def rsa_coefficient_plot(results, analysis_label, save_path=None,**kwargs):
    results = results[results['analysis'] == analysis_label]
    if analysis_label == 'ers':
        figsize =(3.5,4)
        title = 'Encoding Feedback to \nRetrieval Choice RSA'
        xticks = [1,2,3,4]
        xticklabels=['Encoding-\nRetrieval\nMatch', '|Value\nDifference|', 'Encoding-\nRetrieval\nMatch', '|Value\nDifference|']
        y = [
            results[(results.roi == 'vmpfc') & (results.coefficient == 'enc_ret_match')].estimate.iloc[0],
            results[(results.roi == 'vmpfc') & (results.coefficient == 'value_diff')].estimate.iloc[0],
            results[(results.roi == 'hipp') & (results.coefficient == 'enc_ret_match')].estimate.iloc[0],
            results[(results.roi == 'hipp') & (results.coefficient == 'value_diff')].estimate.iloc[0]
        ]
        err = [
            results[(results.roi == 'vmpfc') & (results.coefficient == 'value_diff')].se.iloc[0],
            results[(results.roi == 'vmpfc') & (results.coefficient == 'enc_ret_match')].se.iloc[0],
            results[(results.roi == 'hipp') & (results.coefficient == 'value_diff')].se.iloc[0],
            results[(results.roi == 'hipp') & (results.coefficient == 'enc_ret_match')].se.iloc[0]
        ]
    else:
        xticks=[1.5,3.5]
        xticklabels=['|Value\nDifference|', '|Value\nDifference|']
        y = [
            results[(results.roi == 'vmpfc') & (results.coefficient == 'value_diff')].estimate.iloc[0],
            results[(results.roi == 'hipp') & (results.coefficient == 'value_diff')].estimate.iloc[0]
        ]
        err = [
            results[(results.roi == 'vmpfc') & (results.coefficient == 'value_diff')].se.iloc[0],
            results[(results.roi == 'hipp') & (results.coefficient == 'value_diff')].se.iloc[0]
        ]
        if analysis_label == 'fb':
            title = 'Value RSA during Feedback'
            figsize=(2.3,3)
        else:
            title = 'Old Object Value RSA\nduring Retrieval Choice'
            figsize=(2.3,3.3)

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    fig.suptitle(title, fontsize=16)
    
    ax.errorbar(x = xticks, y = y, yerr=err, fmt='o', capsize=5, color='royalblue')
    ax.axhline(0, color='gray', linestyle='--')
    ax.set_xticks(xticks,labels=xticklabels, fontsize=8)
    ax.set_xlabel('vmPFC         Hipp', fontsize=12)
    ax.set_ylabel('Coefficient Estimate')
    ax.set_title(kwargs.get("title", ''))
    ax.set_xlim(0.5,4.5)
    
    if analysis_label == 'ers':
        ax.text(0.94, 0.027, '*', fontsize=16)
        ax.text(2.94, 0.027, '*', fontsize=16)
        ax.set_yticks(np.arange(-0.01, 0.03, 0.01))
        ax.set_ylim(-0.011,)
    elif analysis_label == 'fb':
        ax.text(1.4, 0.001, '*', fontsize=16)
        ax.text(3.4, 0.001, '*', fontsize=16)
        ax.set_ylim(-0.021,0.001)
        ax.set_yticks([-0.02,-0.01,0])
    elif analysis_label == 'choice':
        ax.text(1.35, 0.002, 'n.s.', fontsize=8)
        ax.text(3.35, 0.002, 'n.s.', fontsize=8)
        ax.set_ylim(-0.021,0.001)
        ax.set_yticks([-0.02,-0.01,0])
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    plt.show()






### not currently using
def rsa_value_models(patterns, trial_type):
    """Compute correlation of data RDMs to value model RDMs"""
    group_corrs_z = []
    for subj in range(1, 32):
        beh_data = get_beh_data(subj)
        if trial_type == 'fb':
            mask = beh_data.OldT == 0
            vals = beh_data[mask].Outcome.values
        elif trial_type == 'choice':
            mask = beh_data.OldT == 1
            vals = beh_data[mask].ObjPP.values
        elif trial_type == 'choice_new':
            trial_type = 'choice'
            mask = beh_data.OldT == 0
            vals = beh_data[mask].Outcome.values
        runs = beh_data.Run.values[mask]

        X = patterns[subj][trial_type][mask]
        triu_idx = np.triu_indices(len(X), k=1)
        across_run_mask = runs[triu_idx[0]] != runs[triu_idx[1]]

        # neural RDM (pairwise dissimilarities)
        neural_rdm_upper = (1 - np.corrcoef(X, rowvar=True))[triu_idx][across_run_mask]
        # compute model RDM (pairwise differences)
        model_rdm_upper = np.abs(vals[:, None] - vals[None, :])[triu_idx][across_run_mask]

        r = np.corrcoef(neural_rdm_upper, model_rdm_upper)[0, 1]
        group_corrs_z.append(np.arctanh(r))  # Fisher z-transform
    print('Group t-test against 0: p =', ttest_1samp(group_corrs_z, 0).pvalue)
    return group_corrs_z


######## for permutation testing

def get_encoding_retrieval_indices(sub_num, only_unlucky=False, return_values=False, return_runs=False):
    """
    find retrieval trials and their corresponding encoding trials
    exclude pairs with encoding trials having no response
    """
    beh_data = get_beh_data(sub_num)
    encoding_indices, retrieval_indices, value, run = [],[],[],[]
    for i in range(len(beh_data)):
        if beh_data.OldT.iloc[i] == 1:
            enc_trial = beh_data.index[beh_data.Trial == beh_data.encTrialNum.iloc[i]] # idx of row whose Trial is the encTrialNum of retrieval trial
            if len(enc_trial) == 1: # this rules out instances when the encoding trial was invalid (no response) and is therefore absent in beh_data
                if not only_unlucky or beh_data.Q_diff.iloc[i] < 0: # either including all trials, or if not, just the unlucky retrieval choices
                    encoding_indices.append(enc_trial[0])
                    retrieval_indices.append(i)
                    value.append(beh_data.ObjPP.iloc[i])
                    run.append(beh_data.Run.iloc[i])
    if return_values and return_runs:
        return np.array(encoding_indices), np.array(retrieval_indices), np.array(value), np.array(run)
    elif return_values:
        return np.array(encoding_indices), np.array(retrieval_indices), np.array(value)
    return np.array(encoding_indices), np.array(retrieval_indices)


def permute_retrieval_indices(encoding_idx, retrieval_idx, values_to_match=None, min_sep=10, max_attempts=100):
    """
    Permute retrieval_idx while matching value pairings, enforcing a minimum separation of 10 trials.
    """
    if values_to_match is None:
        values_to_match = np.zeros_like(retrieval_idx)
    permuted = np.empty_like(retrieval_idx)
    for val in np.unique(values_to_match):
        idxs = np.nonzero(values_to_match == val)[0]
        if len(idxs) <= 1:
            print(f"Warning: only 1 datapoint for value group during permutation!")
        # try several times until distance condition is met
        for _ in range(max_attempts):
            shuffled = np.random.permutation(retrieval_idx[idxs])
            # check minimum distance constraint
            too_close = np.abs(shuffled - encoding_idx[idxs]) < min_sep
            if not np.any(too_close):
                permuted[idxs] = shuffled
                break
        else:
            raise ValueError(f"Could not satisfy permutation tests in {max_attempts} attempts.")
    return permuted


def ers_model(patterns, trial_type='fb_to_choice', n_perm=1000):
    """fb to choice ers helper"""
    group_ers = []
    subj_data = []
    for subj in range(1,32):
        corr_matrix = compute_corrs(patterns, subj, trial_type)
        encoding_indices, retrieval_indices, values = get_encoding_retrieval_indices(subj, return_values=True)
        trial_ers_z = np.arctanh(corr_matrix[encoding_indices,retrieval_indices])
        group_ers.append(np.mean(trial_ers_z))
        subj_data.append((corr_matrix, encoding_indices, retrieval_indices, values))
    
    group_null = []
    for _ in tqdm(range(n_perm)):
        subj_nulls = []
        for corr_matrix, encoding_indices, retrieval_indices, values in subj_data:
            permuted_retrieval = permute_retrieval_indices(encoding_indices, retrieval_indices,
                                                            values_to_match = values, min_sep=10)
            perm_ers_z = np.arctanh(corr_matrix[encoding_indices,permuted_retrieval])
            subj_nulls.append(np.mean(perm_ers_z))
        # now we need to boostrap (sample with replacement) the subject null values to account for subject variability
        # subj_nulls = np.random.choice(subj_nulls, replace=True)
        group_null.append(np.mean(subj_nulls))  # group-level mean of the boostrapped sample

    print(f'Permutation test p = {np.mean( group_null > np.mean(group_ers) )}')
    return group_ers, group_null


def ers_kernel(patterns, trial_type='fb_to_choice'):
    enc_to_ret,ret_to_enc = [],[] 
    for sub_num in range(1,32):
        sub_enc_to_ret,sub_ret_to_enc = [],[] 
        beh_data = get_beh_data(sub_num)
        corr_matrix = compute_corrs(patterns, sub_num, trial_type)
        encoding_indices,retrieval_indices = get_encoding_retrieval_indices(sub_num)

        for enc_idx,ret_idx in zip(encoding_indices, retrieval_indices):
            enc_window_vals = np.repeat(np.nan, 11) # 5 trials before encoding and 5 trials after
            for i,step in enumerate(range(-5,6)):
                enc_idx_to_check = enc_idx + step
                # make sure it's a valid trial and control to be not crossing a reversal
                if 0 < enc_idx_to_check < len(beh_data) and beh_data.LuckyDeck.iloc[enc_idx_to_check] == beh_data.LuckyDeck.iloc[enc_idx]:
                    # if beh_data.Outcome.iloc[enc_idx_to_check] == beh_data.Outcome.iloc[ret_idx]:
                    enc_window_vals[i] = corr_matrix[enc_idx_to_check,ret_idx]
            sub_enc_to_ret.append(enc_window_vals)

            ret_window_vals = np.repeat(np.nan, 11) 
            for i,step in enumerate(range(-5,6)): 
                ret_idx_to_check = ret_idx + step
                if 0 < ret_idx_to_check < len(beh_data) and beh_data.LuckyDeck.iloc[ret_idx_to_check] == beh_data.LuckyDeck.iloc[ret_idx]: 
                    # if beh_data.ObjPP.iloc[ret_idx_to_check] == beh_data.ObjPP.iloc[ret_idx]:
                    ret_window_vals[i] = corr_matrix[enc_idx, ret_idx_to_check]
            sub_ret_to_enc.append(ret_window_vals)

        # get subject mean at each index and add to the group array 
        enc_to_ret.append(np.nanmean(sub_enc_to_ret, axis=0))
        ret_to_enc.append(np.nanmean(sub_ret_to_enc, axis=0))

    return enc_to_ret, ret_to_enc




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


