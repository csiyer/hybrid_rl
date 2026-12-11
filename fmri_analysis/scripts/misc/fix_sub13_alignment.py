"""Fix the off-by-one alignment of model-derived columns for subject 13 in hybrid_data.csv.

Subject 13 has no trial 60 (it is coded as run 0 in Performance_5.mat), so run 1 has 59 rows.
In hybrid_data.csv (the original from rgerraty/hybrid_mri/behavior, and the local copy built from
it) every model-derived column is one row too early from run 2 on: the row for trial t holds the
value for the next row's trial. Evidence: in runs 2-5, Q_chosen matches the chosen deck's Q
(Q_red/Q_blue by ChooseRed) on ~50% of trials; after shifting these columns down one row it
matches on 100%, PE == Outcome - Q_chosen on 100%, and Ep_lik is non-missing exactly on old
trials. Run 1 is already aligned. No other subject is affected.

Fix: shift the model columns down one row for subject 13 from trial 61 on; trial 61's own values
are not in the file, so they are set to NaN. Ep_lik_enc / Ep_lik_norm_enc (the old trial's
Ep_lik copied back to its encoding trial) are then recomputed for subject 13.

The encoding trial is taken from encTrialNum, not Trial - Delay: Delay counts presented trials,
so for subject 13 Trial - Delay is one too high when the gap at trial 60 lies in between (10 old
trials). encTrialNum matches the shared object on every old trial for every subject.

memory_data_for_model.csv (subsequent-memory models) was built from the misaligned file:
abs_PE = |PE_norm| of the encoding trial's row, which for subject 13 after trial 60 is the next
trial's PE. Its rows carry no trial number, so each subject-13 row is matched to its encoding
trial by (|PE_norm| in the original file, Outcome == Val), which must be unique, and abs_PE is
replaced with the corrected |PE_norm| of that trial.

usage: python scripts/misc/fix_sub13_alignment.py data/hybrid_data.csv [data/memory_data_for_model.csv]
       (copies each original to presub13fix/<name> next to it, then overwrites it)
"""
import sys
import shutil
from pathlib import Path
import numpy as np
import pandas as pd

SUB, FIRST_SHIFTED_TRIAL = 13, 61
MODEL_COLS = ['Q_chosen_norm', 'Q_unchosen_norm', 'Q_diff_norm', 'PE_norm',
              'Q_chosen', 'Q_unchosen', 'Q_diff', 'Q_red', 'Q_blue', 'PE',
              'Inc_lik', 'Ep_lik', 'Inc_lik_norm', 'Ep_lik_norm', 'Lik_rat', 'Lik_rat_norm']
ENC_COLS = {'Ep_lik_enc': 'Ep_lik', 'Ep_lik_norm_enc': 'Ep_lik_norm'}


def q_chosen_agreement(s):
    q = np.where(s.ChooseRed == 1, s.Q_red, s.Q_blue)
    ok = s.ChooseRed.notna() & s.Q_chosen.notna()
    return np.isclose(q[ok], s.Q_chosen[ok]).mean()


def enc_values(s, src):
    """Copy each old trial's value back to its encoding trial (encTrialNum)."""
    out = pd.Series(np.nan, index=s.index)
    trial_to_idx = dict(zip(s.Trial, s.index))
    for _, row in s[(s.OldT == 1) & s.encTrialNum.notna()].iterrows():
        enc = trial_to_idx.get(int(row.encTrialNum))
        if enc is not None and pd.notna(row[src]):
            out[enc] = row[src]
    return out


def fix(d):
    is_sub = d.Sub == SUB
    s = d[is_sub].sort_values('Trial')
    late = s.Trial >= FIRST_SHIFTED_TRIAL
    assert q_chosen_agreement(s[late]) < 0.7, 'subject 13 already looks aligned; not shifting again'

    # the recomputed encoding columns must reproduce the file for unaffected subjects
    for sub in d.Sub.unique():
        if sub == SUB:
            continue
        o = d[d.Sub == sub].sort_values('Trial')
        for col, src in ENC_COLS.items():
            a, b = enc_values(o, src), o[col]
            assert ((a.isna() & b.isna()) | np.isclose(a, b)).all(), f'{col} recompute mismatch, sub {sub}'

    shifted = s[MODEL_COLS].shift(1)
    shifted.loc[s.Trial == FIRST_SHIFTED_TRIAL, :] = np.nan
    s.loc[late, MODEL_COLS] = shifted.loc[late]
    for col, src in ENC_COLS.items():
        s[col] = enc_values(s, src)

    assert q_chosen_agreement(s) == 1.0
    pe_ok = s.PE.notna() & s.Outcome.notna() & s.Q_chosen.notna()
    assert np.isclose(s.Outcome[pe_ok] - s.Q_chosen[pe_ok], s.PE[pe_ok]).all()
    assert (s.Ep_lik.notna() & s.RT.notna() <= (s.OldT == 1)).all(), 'Ep_lik on a new trial'

    d = d.copy()
    d.loc[s.index, MODEL_COLS + list(ENC_COLS)] = s[MODEL_COLS + list(ENC_COLS)]
    return d


def fix_memory(m, orig, fixed):
    o, f = orig[orig.Sub == SUB].set_index('Trial'), fixed[fixed.Sub == SUB].set_index('Trial')
    m = m.copy()
    n_changed = 0
    for i, r in m[m.subject == SUB].iterrows():
        match = o.index[np.isclose(o.PE_norm.abs(), r.abs_PE) & np.isclose(o.Outcome, r.Val)]
        assert len(match) == 1, f'memory row {i}: {len(match)} candidate encoding trials'
        new = abs(f.loc[match[0], 'PE_norm'])
        n_changed += not np.isclose(new, r.abs_PE)
        m.loc[i, 'abs_PE'] = new
    print(f'memory data: abs_PE changed on {n_changed} of {(m.subject == SUB).sum()} subject-{SUB} rows')
    return m


def backup_and_write(df, path):
    backup = path.parent / 'presub13fix' / path.name
    backup.parent.mkdir(exist_ok=True)
    if not backup.exists():
        shutil.copy2(path, backup)
    df.to_csv(path, index=False)
    print(f'wrote {path} (backup: {backup})')


if __name__ == '__main__':
    path = Path(sys.argv[1])
    d = pd.read_csv(path)
    fixed = fix(d)
    changed = ~((d.isna() & fixed.isna()) | (d == fixed))
    print(f'changed cells: {int(changed.values.sum())} (rows: {int(changed.any(axis=1).sum())}, all subject '
          f'{sorted(d.Sub[changed.any(axis=1)].unique())})')
    if len(sys.argv) > 2:  # fix the memory data first: it needs the original hybrid data to locate trials
        mpath = Path(sys.argv[2])
        backup_and_write(fix_memory(pd.read_csv(mpath), d, fixed), mpath)
    backup_and_write(fixed, path)
