"""EVs for the reversal models (revt_models/): does the episodic signal weaken for objects encoded later in a reversal?
Behaviour: objects encoded later after a reversal are later used less memory-optimally (rmodels.R submem model,
EncRevT_c), and their value drives the old-object choice less (model_encoding, ObjPP x EncRevT).

  csi_model3_sme      (1)  feedback: new-object subsequent memory (later chosen memory-optimally or not) x revT
     FB_sme_c              new-object feedback rows. Objects later chosen in an old-object trial (the encoding trials of
                           the ep_lik_enc models): +1 memory-optimal / -1 not, minus the run mean over those rows;
                           others (never return, or the old-object trial got no response): 0
     FB_revTxsme_c         (RevT - run mean over the same rows) x FB_sme_c; 0 elsewhere
  csi_model2_encrevt  (2a) choice: old card value x the revT at which the old object was encoded
                           (now glms/other_models/model3_values_encrevt; 1 and 2b were never run, archived)
     choice_oldval_c       old-object choice rows: ObjPP - run mean
     choice_encrevT_c      old-object choice rows: EncRevT - run mean
     choice_oldvalxencrevT_c  their product
  csi_model3_payrevt  (2b) feedback: value shown with a new object x revT at encoding
     FB_pay_new_c          new-object feedback rows: Outcome - run mean over new rows
     FB_revTxpay_new_c     (RevT - run mean over new rows) x FB_pay_new_c
FB_revT_new_c / FB_revT_old_c (new- and old-object revT slopes) come from make_enc_evs.py.

Rows are matched to trials as in make_enc_evs.py (the last len(EV) valid trials of the run) and checked against the
existing EVs: FB / choice onsets, FBpay = Outcome, fb_revT and choice_revT = RevT, FB_noc = new-object feedback,
choice_oldt = old-object choice onsets, oldval = round(ObjPP - 0.5, 1).

usage (from fmri_analysis/):  python scripts/univariate/evs/make_revt_evs.py <source behavior dir> <output dir>
"""
import os, sys
import numpy as np, pandas as pd

SRC, OUT = sys.argv[1], sys.argv[2]
FA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')
d = pd.read_csv(os.path.join(FA, 'data', 'hybrid_data.csv'))

# subsequent OptObj for each encoding trial (the later old-object trial whose encTrialNum is this trial). Old trials
# without a response (Resp missing; 104 trials) are left out: their OptObj is filled in (the missed choice counts as
# "not the old object"), but no choice was made. (13 old trials of subjects 4 and 5 have a response but no RT; they
# stay.) What's left are exactly the encoding trials of make_enc_evs.py (Ep_lik_enc defined).
old = d[(d.OldT == 1) & d.OptObj.notna() & d.Resp.notna()][['Sub', 'encTrialNum', 'OptObj']]
assert not old.duplicated(['Sub', 'encTrialNum']).any()
d = d.merge(old.rename(columns={'encTrialNum': 'Trial', 'OptObj': 'SubseqOpt'}), on=['Sub', 'Trial'], how='left',
            validate='1:1')
assert (d.loc[d.SubseqOpt.notna(), 'OldT'] == 0).all()
assert (d.SubseqOpt.notna() == d.Ep_lik_enc.notna()).all()   # same events as the ep_lik_enc models


def read_ev(path):
    ev = np.loadtxt(path, ndmin=2)
    return ev[:0] if (len(ev) == 1 and not ev.any()) else ev


def write_ev(path, onset, dur, val):
    ev = np.column_stack([onset, dur, val]) if len(onset) else np.zeros((1, 3))
    np.savetxt(path, ev, fmt=['%.4f', '%.4f', '%.5f'], delimiter=' ')


def match(rd, ev):
    k = len(ev)
    assert 0 < k <= len(rd) and len(rd) - k <= 2, (len(rd), k)
    return rd.iloc[len(rd) - k:].reset_index(drop=True)


stats = []
for sub in sorted(d.Sub.unique()):
    src = os.path.join(SRC, f'{sub:02d}_output', 'EV_files')
    out = os.path.join(OUT, f'{sub:02d}_output', 'EV_files'); os.makedirs(out, exist_ok=True)
    for run in sorted(d[d.Sub == sub].Run.unique()):
        rd = d[(d.Sub == sub) & (d.Run == run) & d.RT.notna()].sort_values('Trial')
        # ---------- feedback
        fb = read_ev(f'{src}/FB_run{run}.txt'); m = match(rd, fb); on, du = fb[:, 0], fb[:, 1]
        pay = read_ev(f'{src}/FBpay_run{run}.txt')
        assert np.allclose(pay[:, 0], on) and np.allclose(pay[:, 2], m.Outcome), (sub, run, 'FBpay')
        rv = read_ev(f'{src}/fb_revT_run{run}.txt')
        assert np.allclose(rv[:, 0], on) and np.allclose(rv[:, 2], m.RevT), (sub, run, 'fb_revT')
        new = (m.OldT == 0).values
        assert np.allclose(read_ev(f'{src}/FB_noc_run{run}.txt')[:, 0], on[new]), (sub, run, 'FB_noc')
        rt = m.RevT.values.astype(float)
        # (1) subsequent memory
        s = m.SubseqOpt.notna().values
        assert s.sum() >= 2 and not (s & ~new).any(), (sub, run, s.sum())
        sme = np.where(s, np.where(m.SubseqOpt == 1, 1.0, -1.0), 0.0)
        sme_c = np.where(s, sme - sme[s].mean(), 0.0)
        write_ev(f'{out}/FB_sme_c_run{run}.txt', on[new], du[new], sme_c[new])
        write_ev(f'{out}/FB_revTxsme_c_run{run}.txt', on[new], du[new], np.where(s, (rt - rt[s].mean()) * sme_c, 0.0)[new])
        # (2b) value shown with a new object
        pay_c = m.Outcome.values - m.Outcome.values[new].mean()
        write_ev(f'{out}/FB_pay_new_c_run{run}.txt', on[new], du[new], pay_c[new])
        write_ev(f'{out}/FB_revTxpay_new_c_run{run}.txt', on[new], du[new], ((rt - rt[new].mean()) * pay_c)[new])
        # ---------- choice
        ch = read_ev(f'{src}/choice_run{run}.txt'); c = match(rd, ch); con, cdu = ch[:, 0], ch[:, 1]
        crv = read_ev(f'{src}/choice_revT_run{run}.txt')
        assert np.allclose(crv[:, 0], con) and np.allclose(crv[:, 2], c.RevT), (sub, run, 'choice_revT')
        o = (c.OldT == 1).values
        assert np.allclose(read_ev(f'{src}/choice_oldt_run{run}.txt')[:, 0], con[o]), (sub, run, 'choice_oldt')
        ov = read_ev(f'{src}/oldval_run{run}.txt')
        assert np.allclose(ov[:, 0], con[o]) and np.allclose(ov[:, 2], np.round(c.ObjPP[o] - 0.5, 1)), (sub, run, 'oldval')
        assert c.EncRevT[o].notna().all() and o.sum() >= 3, (sub, run)
        val_c = (c.ObjPP[o] - c.ObjPP[o].mean()).values
        enc_c = (c.EncRevT[o] - c.EncRevT[o].mean()).values
        write_ev(f'{out}/choice_oldval_c_run{run}.txt', con[o], cdu[o], val_c)
        write_ev(f'{out}/choice_encrevT_c_run{run}.txt', con[o], cdu[o], enc_c)
        write_ev(f'{out}/choice_oldvalxencrevT_c_run{run}.txt', con[o], cdu[o], val_c * enc_c)
        stats.append(dict(Sub=sub, Run=run, n_new=new.sum(), n_sme=s.sum(), n_sme_opt=(sme == 1).sum(), n_old_choice=o.sum(),
                          r_sme_revT=np.corrcoef(sme[s], rt[s])[0, 1] if np.ptp(sme[s]) else np.nan,
                          r_val_encrevT=np.corrcoef(val_c, enc_c)[0, 1],
                          r_pay_revT=np.corrcoef(pay_c[new], rt[new])[0, 1]))

st = pd.DataFrame(stats)
st.to_csv(os.path.join(OUT, 'revt_ev_summary.csv'), index=False)
print(f'{len(st)} runs, {st.Sub.nunique()} subjects')
print(st[['n_new', 'n_sme', 'n_sme_opt', 'n_old_choice']].describe().loc[['min', '50%', 'max']].to_string())
print('runs where SME is constant (all optimal or all not):', int(st.r_sme_revT.isna().sum()))
print('median within-run r: sme~revT %.2f, oldval~encrevT %.2f, pay~revT %.2f'
      % (st.r_sme_revT.median(), st.r_val_encrevT.median(), st.r_pay_revT.median()))
