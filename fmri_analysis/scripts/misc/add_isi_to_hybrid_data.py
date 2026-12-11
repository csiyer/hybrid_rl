"""Add the inter-trial intervals to data/hybrid_data.csv (once), so analysis code only reads the file.

Columns (seconds, NaN on the first trial of each run):
  iti_fromchoice  onset of this trial's choice period - onset of the previous trial's choice period
  iti_fromfb      onset of this trial's choice period - start of the previous trial's ISI (end of its feedback)
Both come from each subject's Performance_5.mat on the locker. Subject 13's unanswered trial 60 (resp == 0, coded as
run 0) is dropped, as in hybrid_data.csv. This used to be behavior_plotting_fxns.add_isi_to_data(save=True), called from
behavior.ipynb, which rewrote hybrid_data.csv (with any columns the notebook had added) on every run.

By default the script only checks: it recomputes the columns and reports whether the file already has them. With
--write it writes them, after copying the current file to data/backups/hybrid_data_<date>.csv. After writing, copy the
new file to the other locations (see docs/2026-12-3-fixes.md, "Where the corrected files are").

usage (from fmri_analysis/):  python scripts/misc/add_isi_to_hybrid_data.py [--write]
"""
import os, sys, shutil, datetime
import numpy as np, pandas as pd, scipy.io

BEH = '/Volumes/shohamy-locker/shohamy_from_labshare/rgerraty/hybrid_mri/behavior'
CSV = 'data/hybrid_data.csv'
COLS = ['iti_fromfb', 'iti_fromchoice']


def compute_isi(data):
    out = pd.DataFrame(np.nan, index=data.index, columns=COLS)
    for sub in data.Sub.unique():
        p = scipy.io.loadmat(f'{BEH}/{sub:02d}_output/Performance_5.mat')['Performance']
        choice_on = p['time'][0, 0]['startChoice'][0, 0][0]     # onset of the choice period
        isi_on = p['time'][0, 0]['startISI'][0, 0][0]           # end of feedback
        run_of = p['cond'][0, 0]['Run'][0, 0][0]
        if sub == 13:                                           # trial 60 was never answered and isn't in the csv
            keep = p['choose'][0, 0]['resp'][0, 0][0] != 0
            choice_on, isi_on, run_of = choice_on[keep], isi_on[keep], run_of[keep]
        for run in data[data.Sub == sub].Run.unique():
            rows = data.index[(data.Sub == sub) & (data.Run == run)]
            c, i = choice_on[run_of == run], isi_on[run_of == run]
            assert len(c) == len(rows), (sub, run, len(c), len(rows))
            out.loc[rows, 'iti_fromchoice'] = np.r_[np.nan, np.diff(c)]
            out.loc[rows, 'iti_fromfb'] = np.r_[np.nan, c[1:] - i[:-1]]
    return out


if __name__ == '__main__':
    if not os.path.isdir(BEH):
        sys.exit(f'locker not mounted: {BEH}')
    d = pd.read_csv(CSV)
    new = compute_isi(d)
    if all(c in d for c in COLS) and all(np.allclose(d[c], new[c], equal_nan=True, atol=1e-9) for c in COLS):
        print(f'{CSV} already has correct {COLS}; nothing to do')
        sys.exit(0)
    print(f'{CSV}: {COLS} missing or different')
    if '--write' not in sys.argv:
        sys.exit('run with --write to update the file')
    os.makedirs('data/backups', exist_ok=True)
    bak = f'data/backups/hybrid_data_{datetime.date.today()}.csv'
    shutil.copy2(CSV, bak)
    for c in COLS:
        d[c] = new[c]
    d.to_csv(CSV, index=False)
    print(f'wrote {CSV} (previous version in {bak}); now copy it to the locker and Ginsburg')
