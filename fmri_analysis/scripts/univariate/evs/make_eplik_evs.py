"""Build EV files for the alternative episodic likelihood (see compute_ep_lik_alt.R).

For every subject and run, each new EV reuses the onsets and durations of an existing EV built by
scripts/univariate/evs/make_new_evs.py, and only replaces the parametric value:

  choice_eplik_run<r>.txt   (choice, old trials, value = Ep_lik)      ->  choice_eplik_alt_run<r>.txt     (Ep_lik_alt)
                                                                         choice_eplik_altval_run<r>.txt  (Ep_lik_alt_val)
  FB_eplik_enc_run<r>.txt   (feedback of encoding trials, value =    ->  FB_eplik_enc_alt_run<r>.txt     (Ep_lik_alt, shifted)
                             the later old trial's Ep_lik)               FB_eplik_enc_altval_run<r>.txt  (Ep_lik_alt_val, shifted)

Rows are matched to trials, and the match is checked: every existing EV row's value must equal round(Ep_lik, 5)
(or round(Ep_lik_enc, 5)) of the trial it is matched to. make_new_evs.py writes, in trial order, the valid
(non-missing RT) trials of the run that have a value, after dropping the first trials whose onset falls in the
6 removed TRs, so the EV rows are the last len(EV) of those trials. The trial set is kept identical to the
existing EVs (subject 13's trial 61, which has no Ep_lik after the alignment fix, stays out).

usage (from fmri_analysis/):  python scripts/univariate/evs/make_eplik_evs.py
"""
import os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = '/Volumes/shohamy-locker/shohamy_from_labshare/rgerraty/hybrid_mri/behavior'   # existing EVs
FA = os.path.join(HERE, '..', '..', '..')
OUT = os.path.join(FA, 'data', 'ev_files', 'ep_lik_v2')
FIXES = os.path.join(FA, 'data', 'ev_files', 'fixes_2026-12-08')   # base EVs rebuilt on 2026-12-08 (subject 13 run 2 inc_lik)

d = pd.read_csv(os.path.join(FA, 'data', 'hybrid_data.csv'))
a = pd.read_csv(os.path.join(FA, 'data', 'ep_lik', 'ep_lik_alt.csv'))
d = d.merge(a[['Sub', 'Trial', 'Ep_lik_alt', 'Ep_lik_alt_val', 'Ep_lik_red', 'Inc_lik_full', 'Inc_lik_red']],
            on=['Sub', 'Trial'], how='left', validate='1:1')
# same trial set as the original Ep_lik
for c in ['Ep_lik_alt', 'Ep_lik_alt_val', 'Ep_lik_red']:
    d.loc[d.Ep_lik.isna(), c] = np.nan
assert d.loc[d.OldT == 0, 'Ep_lik_alt'].abs().max() == 0 or d.loc[d.OldT == 0, 'Ep_lik_alt'].isna().all()


# inc_lik: subject 13's trial 61 has a response but no model values; as in make_new_evs.py, it gets its run's mean
# (the 2026-12-08 base EV choice_inclik includes it with that value)
for c in ['Inc_lik', 'Inc_lik_full', 'Inc_lik_red']:
    f = d[c].fillna(d.groupby(['Sub', 'Run'])[c].transform('mean'))
    d[c + '_filled'] = f.where(d.RT.notna())


def enc_values(s, src):
    """Copy each old trial's value back to its encoding trial (encTrialNum); as in misc/fix_sub13_alignment.py."""
    out = pd.Series(np.nan, index=s.index)
    trial_to_idx = dict(zip(s.Trial, s.index))
    for _, row in s[(s.OldT == 1) & s.encTrialNum.notna()].iterrows():
        enc = trial_to_idx.get(int(row.encTrialNum))
        if enc is not None and pd.notna(row[src]):
            out[enc] = row[src]
    return out


for sub in d.Sub.unique():
    s = d[d.Sub == sub].sort_values('Trial')
    # sanity: recomputing Ep_lik_enc this way reproduces the csv
    chk = enc_values(s, 'Ep_lik')
    assert ((chk.isna() & s.Ep_lik_enc.isna()) | np.isclose(chk, s.Ep_lik_enc)).all(), sub
    for c in ['Ep_lik_alt', 'Ep_lik_alt_val', 'Ep_lik_red']:
        d.loc[s.index, c + '_enc'] = enc_values(s, c)


def read_ev(path):
    ev = np.loadtxt(path, ndmin=2)
    return ev[:0] if (len(ev) == 1 and not ev.any()) else ev       # "0 0 0" = empty regressor


def write_ev(path, ev):
    if len(ev) == 0:
        ev = np.zeros((1, 3))
    np.savetxt(path, ev, fmt=['%.4f', '%.4f', '%.5f'], delimiter=' ')


n_files = n_rows = 0
for sub in sorted(d.Sub.unique()):
    sdir = f'{sub:02d}_output'
    os.makedirs(os.path.join(OUT, sdir, 'EV_files'), exist_ok=True)
    for run in sorted(d[d.Sub == sub].Run.unique()):
        rd = d[(d.Sub == sub) & (d.Run == run) & d.RT.notna()].sort_values('Trial')
        for src_name, key, new in [('choice_eplik', 'Ep_lik', [('choice_eplik_alt', 'Ep_lik_alt'), ('choice_eplik_altval', 'Ep_lik_alt_val'),
                                                            ('choice_eplik_red', 'Ep_lik_red')]),
                                   ('FB_eplik_enc', 'Ep_lik_enc', [('FB_eplik_enc_alt', 'Ep_lik_alt_enc'), ('FB_eplik_enc_altval', 'Ep_lik_alt_val_enc'),
                                                                   ('FB_eplik_enc_red', 'Ep_lik_red_enc')]),
                                   ('choice_inclik', 'Inc_lik_filled', [('choice_inclik_full', 'Inc_lik_full_filled'),
                                                                        ('choice_inclik_red', 'Inc_lik_red_filled')])]:
            src_dir = FIXES if os.path.exists(os.path.join(FIXES, sdir, 'EV_files', f'{src_name}_run{run}.txt')) else SRC
            ev = read_ev(os.path.join(src_dir, sdir, 'EV_files', f'{src_name}_run{run}.txt'))
            cand = rd[rd[key].notna()]
            k = len(ev)
            assert k <= len(cand), (sub, run, src_name)
            m = cand.iloc[len(cand) - k:]
            dropped = cand.iloc[:len(cand) - k]
            assert np.allclose(ev[:, 2], np.round(m[key].values, 5), atol=1.5e-5), (sub, run, src_name)
            assert len(dropped) <= 2, (sub, run, src_name, len(dropped))      # only trials in the first 12 s
            for out_name, col in new:
                vals = m[col].values
                assert not np.isnan(vals).any(), (sub, run, out_name)
                write_ev(os.path.join(OUT, sdir, 'EV_files', f'{out_name}_run{run}.txt'),
                         np.column_stack([ev[:, 0], ev[:, 1], vals]))
                n_files += 1; n_rows += k
print(f'wrote {n_files} EV files ({n_rows} rows) for {d.Sub.nunique()} subjects into {OUT}')
d[['Sub', 'Run', 'Trial', 'OldT', 'Ep_lik', 'Ep_lik_alt', 'Ep_lik_alt_val', 'Ep_lik_red', 'Ep_lik_enc', 'Ep_lik_alt_enc',
   'Ep_lik_alt_val_enc', 'Ep_lik_red_enc', 'Inc_lik', 'Inc_lik_full', 'Inc_lik_red']] \
    .to_csv(os.path.join(FA, 'data', 'ep_lik', 'ep_lik_alt_trials.csv'), index=False)
