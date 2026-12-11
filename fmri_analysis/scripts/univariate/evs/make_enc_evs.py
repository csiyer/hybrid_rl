"""EVs for the encoding model (csi_model3_enc, csi_model3_enc_altval): feedback-time episodic likelihood,
built so that each question has a clean regressor.

  Q1  does hippocampal activity at encoding track later episodic choice?          FB_enc_<v>_c      (main effect)
  Q2  does activity on new-object feedback change over the reversal?               FB_revT_new_c
      ... and on old-object feedback (for new - old)?                              FB_revT_old_c
  Q3  does the link between encoding activity and later use change over reversal?  FB_revTxenc_<v>_c

<v> is the episodic likelihood version: `eplik` (Ep_lik_enc, the values used in model 3 and the withold/noold designs)
or `altval` (Ep_lik_alt_val_enc, data/ep_lik/ep_lik_alt_trials.csv). Model 3 used the same Ep_lik_enc values, but raw:
new objects that never come back sat at 0 (above every real value), and FSL's interaction centring put every old-trial
and never-returning feedback event at about +0.55, so its revT x ep_lik_enc term was mostly "revT slope differs for old
vs new feedback" (docs/2026-12-3-fixes.md, section 6).

Every value is centred within its run, over the events the run's design actually contains:
  FB_enc_<v>_c       new-object feedback rows. Encoding trials (the object comes back with a value): value - run mean
                     over encoding trials. New objects that never come back: 0, i.e. at the mean, so they add nothing
                     to the slope (they still share the fb_newt baseline).
  FB_revT_new_c      new-object feedback rows: RevT - run mean of RevT over new-object rows.
  FB_revT_old_c      old-object feedback rows: RevT - run mean of RevT over old-object rows.
  FB_revTxenc_<v>_c  new-object feedback rows: (RevT - mean over encoding trials) x FB_enc_<v>_c; 0 on never-returning.
  FB_payxenc_<v>_c   new-object feedback rows: (Outcome - mean over encoding trials) x FB_enc_<v>_c; 0 on never-returning.
  FB_revTxpayxenc_<v>_c  the three-way product (RevT and Outcome centred over encoding trials) x FB_enc_<v>_c.
  (The outcome main effect on new-object feedback and revT x outcome, FB_pay_new_c and FB_revTxpay_new_c, come from
  make_revt_evs.py.)  <v> = red is the reduced ep_lik (deck + object value vs. deck value alone).
The other regressors (fb, fb_newt = FB_noc, outcome = FBpay, choice, nuisance) are the existing EV files.

Onsets and durations are copied from the existing FB_run<r>.txt (all valid feedback events after the 6 dropped TRs).
Its rows are matched to trials as the last len(FB) valid trials of the run (make_new_evs.py drops events with a negative
onset), and the match is checked against four existing EVs: FBpay values = Outcome, fb_revT values = RevT,
FB_noc onsets = the new-object trials' onsets, FB_eplik_enc rows = the encoding trials (onsets and values).

usage (from fmri_analysis/):
  python scripts/univariate/evs/make_enc_evs.py <source behavior dir> <output dir>
  source: a folder with <sub>_output/EV_files/{FB,FB_noc,FBpay,fb_revT,FB_eplik_enc}_run<r>.txt (locker or Ginsburg copy)
"""
import os, sys
import numpy as np, pandas as pd

SRC, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
FA = os.path.join(HERE, '..', '..', '..')

d = pd.read_csv(os.path.join(FA, 'data', 'hybrid_data.csv'))
alt = pd.read_csv(os.path.join(FA, 'data', 'ep_lik', 'ep_lik_alt_trials.csv'))[['Sub', 'Trial', 'Ep_lik_enc', 'Ep_lik_alt_val_enc', 'Ep_lik_red_enc']]
d = d.merge(alt.rename(columns={'Ep_lik_enc': 'Ep_lik_enc_chk'}), on=['Sub', 'Trial'], how='left', validate='1:1')
assert ((d.Ep_lik_enc.isna() & d.Ep_lik_enc_chk.isna()) | np.isclose(d.Ep_lik_enc, d.Ep_lik_enc_chk)).all()
# the two versions are defined on the same encoding trials
assert (d.Ep_lik_enc.notna() == d.Ep_lik_alt_val_enc.notna()).all()
assert (d.loc[d.Ep_lik_enc.notna(), 'OldT'] == 0).all()          # encoding trials are new-object trials
VERSIONS = {'eplik': 'Ep_lik_enc', 'altval': 'Ep_lik_alt_val_enc', 'red': 'Ep_lik_red_enc'}
assert (d.Ep_lik_enc.notna() == d.Ep_lik_red_enc.notna()).all()


def read_ev(path):
    ev = np.loadtxt(path, ndmin=2)
    return ev[:0] if (len(ev) == 1 and not ev.any()) else ev


def write_ev(path, onset, dur, val):
    ev = np.column_stack([onset, dur, val]) if len(onset) else np.zeros((1, 3))
    np.savetxt(path, ev, fmt=['%.4f', '%.4f', '%.5f'], delimiter=' ')


stats = []
for sub in sorted(d.Sub.unique()):
    sdir = f'{sub:02d}_output'
    src = os.path.join(SRC, sdir, 'EV_files')
    out = os.path.join(OUT, sdir, 'EV_files'); os.makedirs(out, exist_ok=True)
    for run in sorted(d[d.Sub == sub].Run.unique()):
        fb = read_ev(f'{src}/FB_run{run}.txt')
        rd = d[(d.Sub == sub) & (d.Run == run) & d.RT.notna()].sort_values('Trial')
        k = len(fb)
        assert 0 < k <= len(rd) and len(rd) - k <= 2, (sub, run, k, len(rd))
        m = rd.iloc[len(rd) - k:].reset_index(drop=True)
        on, du = fb[:, 0], fb[:, 1]
        # --- checks that the rows are the right trials
        pay = read_ev(f'{src}/FBpay_run{run}.txt')
        assert np.allclose(pay[:, 0], on) and np.allclose(pay[:, 2], m.Outcome), (sub, run, 'FBpay')
        rv = read_ev(f'{src}/fb_revT_run{run}.txt')
        assert np.allclose(rv[:, 0], on) and np.allclose(rv[:, 2], m.RevT), (sub, run, 'fb_revT')
        new = (m.OldT == 0).values
        noc = read_ev(f'{src}/FB_noc_run{run}.txt')
        assert np.allclose(noc[:, 0], on[new]), (sub, run, 'FB_noc')
        enc = m.Ep_lik_enc.notna().values
        epl = read_ev(f'{src}/FB_eplik_enc_run{run}.txt')
        assert np.allclose(epl[:, 0], on[enc]) and np.allclose(epl[:, 2], np.round(m.Ep_lik_enc[enc], 5), atol=1.5e-5), \
            (sub, run, 'FB_eplik_enc')
        assert enc.sum() >= 3 and (new & ~enc).sum() >= 0 and (~new).sum() >= 3, (sub, run, enc.sum(), (~new).sum())
        # --- revT slopes, centred within run over their own events
        rt = m.RevT.values.astype(float)
        write_ev(f'{out}/FB_revT_new_c_run{run}.txt', on[new], du[new], rt[new] - rt[new].mean())
        write_ev(f'{out}/FB_revT_old_c_run{run}.txt', on[~new], du[~new], rt[~new] - rt[~new].mean())
        rt_enc_c = rt - rt[enc].mean()
        pay = m.Outcome.values.astype(float)
        pay_enc_c = pay - pay[enc].mean()
        for v, col in VERSIONS.items():
            x = m[col].values
            xc = np.where(enc, x - np.nanmean(x[enc]), 0.0)
            write_ev(f'{out}/FB_enc_{v}_c_run{run}.txt', on[new], du[new], xc[new])
            write_ev(f'{out}/FB_revTxenc_{v}_c_run{run}.txt', on[new], du[new], np.where(enc, rt_enc_c * xc, 0.0)[new])
            # model 4 (2026-12-08): outcome x ep_lik_enc and revT x outcome x ep_lik_enc, on encoding trials, each term
            # centred over encoding trials (as revT x ep_lik_enc); 0 on never-returning new objects
            write_ev(f'{out}/FB_payxenc_{v}_c_run{run}.txt', on[new], du[new], np.where(enc, pay_enc_c * xc, 0.0)[new])
            write_ev(f'{out}/FB_revTxpayxenc_{v}_c_run{run}.txt', on[new], du[new],
                     np.where(enc, rt_enc_c * pay_enc_c * xc, 0.0)[new])
        stats.append(dict(Sub=sub, Run=run, n_fb=k, n_new=new.sum(), n_enc=enc.sum(), n_old=(~new).sum(),
                          r_revT_eplik=np.corrcoef(rt[enc], m.Ep_lik_enc[enc])[0, 1],
                          r_revT_altval=np.corrcoef(rt[enc], m.Ep_lik_alt_val_enc[enc])[0, 1]))

s = pd.DataFrame(stats)
s.to_csv(os.path.join(OUT, 'enc_ev_summary.csv'), index=False)
print(f'{len(s)} runs, {s.Sub.nunique()} subjects; per run: {s.n_fb.sum()} feedback events = {s.n_new.sum()} new '
      f'({s.n_enc.sum()} encoding) + {s.n_old.sum()} old')
print('median within-run r(revT, ep_lik_enc) on encoding trials: eplik %.2f, altval %.2f'
      % (s.r_revT_eplik.median(), s.r_revT_altval.median()))
