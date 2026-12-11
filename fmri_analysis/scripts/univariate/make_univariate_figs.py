"""Univariate figures -> fmri_analysis/figures/ (the univariate report embeds them from there).

Whole brain (sagittal, coronal, axial in a row; neurological, L on the left, marked; sagittal anterior on the right;
thresholded FLAME z with FSLeyes' Hot [Brain colours] colour map, 0-6; hippocampal mask outlined in blue; MNI152 2 mm
background; each view cropped to the brain, all at the same scale; cursor positions are FSLeyes voxel coordinates):
  wholebrain_m1_eplik_3pt1.png      model1_eplik ep_lik, z > 3.1, cursor at voxel 49 84 29
  wholebrain_m4_new-old_3pt1.png    model4_encoding new-old, z > 3.1, voxel 29 53 29
  wholebrain_m3_qchosen_2pt3.png    model3_values qchose, z > 2.3, voxel 59 50 31

Hippocampus (matplotlib; coronal montage of the 933-voxel Harvard-Oxford hippocampal mask on the MNI152 1 mm brain,
neurological orientation, L on the left):
  hipp_eplik_svc_<model>_z2pt3.png    FLAME z; outline = z > 2.3 SVC clusters (hipp_svc.sh, GRF cluster p < .05 in the mask)
  hipp_eplik_svc_<model>_z3pt1.png    FLAME z; outline = z > 3.1 SVC clusters
  hipp_eplik_randomise_<model>.png    randomise t; outline = voxelwise FWE p < .05 (5,000 sign flips)
Slices: a uniform 6 mm grid of 5 coronal slices. The offset is the one that cuts through the most z > 3.1 SVC clusters
(ties: most outlined voxels); for the full model that is y = -12 ... -36. The randomise figure uses the same grid unless
no FWE voxel falls on it, in which case it gets the 6 mm grid with the most FWE voxels (full model: y = -14 ... -38).

usage (repo root):  python3 fmri_analysis/scripts/univariate/make_univariate_figs.py [--reduced] [--only wholebrain|hipp]
  default: full model (model1_eplik) only; --reduced also makes the reduced-model (other_models/model1_eplik_simplemodels)
  hippocampal figures, named *_reduced.
Needs FSL (FSLDIR; the colour map file comes from its FSLeyes install), and the local results in fmri_analysis/data/Group_Level_MixEff (including svc_hipp/).
"""
import argparse
import os
import tempfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import nibabel as nib
import numpy as np
from nilearn.image import resample_to_img
from PIL import Image

FA = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # fmri_analysis/
R = f'{FA}/data/Group_Level_MixEff'
OUT = f'{FA}/figures'
FSL = os.environ.get('FSLDIR', os.path.expanduser('~/fsl'))
MASK = f'{R}/model1_eplik/ep_lik.gfeat/cope1.feat/randomise_hipp/mask.nii.gz'   # 933-voxel hippocampal mask

WHOLEBRAIN = [  # file, model, contrast, threshold suffix ('' = z > 2.3), cursor (voxel coordinates, MNI 2 mm)
    ('wholebrain_m1_eplik_3pt1', 'model1_eplik', 'ep_lik', '_z31', (49, 84, 29)),
    ('wholebrain_m4_new-old_3pt1', 'model4_encoding', 'new-old', '_z31', (29, 53, 29)),
    ('wholebrain_m3_qchosen_2pt3', 'model3_values', 'qchose', '', (59, 50, 31)),
]
HIPP_MODELS = {'full': 'model1_eplik', 'reduced': 'other_models/model1_eplik_simplemodels'}


def feat(model, c):
    return f'{R}/{model}/{c}.gfeat/cope1.feat'


# ---------------------------------------------------------------- whole brain
CMAP = f'{FSL}/lib/python3.11/site-packages/fsleyes/assets/colourmaps/brain_colours/1hot.cmap'   # Hot [Brain colours]
RADIOLOGICAL = False   # neurological (L on the left), matching the hippocampal montages; FSLeyes' default is radiological


def hot_cmap():
    from matplotlib.colors import ListedColormap
    return ListedColormap(np.loadtxt(CMAP), name='brain_colours_1hot')


def trim(im, pad=6):
    """Crop a white-background image to its content."""
    a = np.asarray(im.convert('L'))
    ys, xs = np.where(a < 250)
    return im.crop((max(xs.min() - pad, 0), max(ys.min() - pad, 0), xs.max() + pad + 1, ys.max() + pad + 1))


def wholebrain(name, model, c, suf, vox, gap=60):
    bg = nib.load(f'{FSL}/data/standard/MNI152_T1_2mm_brain.nii.gz').get_fdata()
    z = nib.load(f'{feat(model, c)}/thresh_zstat1{suf}.nii.gz').get_fdata()
    mask = nib.load(MASK).get_fdata() > 0
    i, j, k = vox
    up = lambda a, f=8: np.kron(a, np.ones((f, f)))   # voxel-edge outline: contour on an upsampled mask
    cmap = hot_cmap()
    views = [  # 2D slices as (rows = up/down, cols = left/right on screen)
        ('sag', lambda v: v[i, :, :].T),                                    # anterior on the right
        ('cor', lambda v: (v[:, j, :] if RADIOLOGICAL else v[::-1, j, :]).T),
        ('ax', lambda v: (v[:, :, k] if RADIOLOGICAL else v[::-1, :, k]).T),
    ]   # MNI 2 mm voxel i runs right -> left, so i order = radiological
    panels = []
    with tempfile.TemporaryDirectory() as tmp:
        for view, sl in views:
            b, zz, mm = sl(bg), sl(z), sl(mask)
            fig = plt.figure(figsize=(b.shape[1] / 20, b.shape[0] / 20)); ax = fig.add_axes([0, 0, 1, 1]); ax.axis('off')
            ax.imshow(np.where(b > 0, b, np.nan), cmap='gray', origin='lower', interpolation='nearest',
                      vmin=0, vmax=np.percentile(bg[bg > 0], 99.5))
            ax.imshow(np.where(zz > 0, zz, np.nan), cmap=cmap, vmin=0, vmax=6, origin='lower', interpolation='nearest')
            if view != 'sag':   # orientation markers
                rr, cc = np.where(b > 0)   # top corners of the brain in this slice
                for x, t, ha in [(cc.min(), 'R' if RADIOLOGICAL else 'L', 'left'), (cc.max(), 'L' if RADIOLOGICAL else 'R', 'right')]:
                    ax.text(x, rr.max(), t, ha=ha, va='top', fontsize=14, color='0.35')
            if mm.any():
                f = 8
                ax.contour(up(mm.astype(float), f), levels=[.5], colors=[(0.3, 0.8, 1)], linewidths=1.2, origin='lower',
                           extent=[-.5, mm.shape[1] - .5, -.5, mm.shape[0] - .5])
            png = f'{tmp}/{view}.png'
            fig.savefig(png, dpi=200, facecolor='white'); plt.close(fig)
            p = trim(Image.open(png).convert('RGB'))
            panels.append(p)   # same scale in every view (1 voxel = 10 px)
    H = max(p.height for p in panels)
    W = sum(p.width for p in panels) + gap * (len(panels) - 1)
    out = Image.new('RGB', (W, H), 'white')
    x = 0
    for p in panels:   # vertically centred
        out.paste(p, (x, (H - p.height) // 2)); x += p.width + gap
    out.save(f'{OUT}/{name}.png')
    print('wrote', f'{OUT}/{name}.png')


# ---------------------------------------------------------------- hippocampus
XLIM, ZLIM = (-42, 42), (-34, 14)   # crop (MNI mm)
VMAX = 4.5
N_SLICES, STEP = 5, 6


def grids():
    return [[s - STEP * i for i in range(N_SLICES)] for s in range(-6, -6 - STEP * 2, -2)]


def best_grid(img, thr, labelled=True):
    """6 mm grid (5 slices) hitting the most clusters (labelled cluster-index map), then the most voxels > thr."""
    m = nib.load(MASK); mk = m.get_fdata() > 0
    v = nib.load(img).get_fdata() * mk
    per = {int(round((m.affine @ [0, j, 0, 1])[1])): v[:, j, :] for j in range(mk.shape[1])}
    def score(ys):
        sl = [per.get(y, np.zeros(1)) for y in ys]
        n = len({k for s in sl for k in np.unique(s[s > thr])}) if labelled else 0
        return (n, sum(int((s > thr).sum()) for s in sl))
    g = max(grids(), key=score)
    return g, score(g)


def montage(name, stat, outline, thr, label, ys):
    bgi = nib.load(f'{FSL}/data/standard/MNI152_T1_1mm_brain.nii.gz'); bg = bgi.get_fdata(); A = bgi.affine
    vox = lambda x, y, z: np.round(np.linalg.inv(A) @ [x, y, z, 1])[:3].astype(int)
    i0, _, k0 = vox(XLIM[0], 0, ZLIM[0]); i1, _, k1 = vox(XLIM[1], 0, ZLIM[1]); ilo, ihi = sorted([i0, i1])
    flip = (lambda a: a[:, ::-1]) if A[0, 0] < 0 else (lambda a: a)   # neurological: L on the left
    ext = [*XLIM, *ZLIM]
    ld = lambda f, interp: resample_to_img(nib.load(f), bgi, interpolation=interp, force_resample=True).get_fdata()
    mask = ld(MASK, 'nearest') > 0
    s = np.where(mask, ld(stat, 'continuous'), np.nan)
    o = (ld(outline, 'nearest') > thr) & mask
    fig, axes = plt.subplots(1, len(ys), figsize=(1.7 * len(ys) + .8, 1.75), gridspec_kw=dict(wspace=.03))
    for ax, y in zip(axes, ys):
        j = vox(0, y, 0)[1]; sl = lambda a: flip(a[ilo:ihi + 1, j, k0:k1 + 1].T)
        ax.imshow(sl(bg), cmap='gray', origin='lower', extent=ext, vmin=0, vmax=np.percentile(bg[bg > 0], 99))
        im = ax.imshow(sl(s), cmap='RdBu_r', vmin=-VMAX, vmax=VMAX, origin='lower', extent=ext, interpolation='nearest')
        if sl(o).any():
            ax.contour(sl(o.astype(float)), levels=[.5], colors='k', linewidths=1.6, origin='lower', extent=ext)
        ax.set_xticks([]); ax.set_yticks([]); [q.set_visible(False) for q in ax.spines.values()]
        ax.set_xlabel(f'y = {y}'.replace('-', '−'), fontsize=9)
    axes[0].text(XLIM[0] + 3, ZLIM[1] - 3, 'L', color='w', fontsize=7, va='top')
    axes[-1].text(XLIM[1] - 3, ZLIM[1] - 3, 'R', color='w', fontsize=7, va='top', ha='right')
    cb = fig.colorbar(im, ax=axes, fraction=.02, pad=.01)
    cb.set_label(label, fontsize=9); cb.ax.tick_params(labelsize=7)
    fig.savefig(f'{OUT}/{name}.png', dpi=300, bbox_inches='tight')
    plt.close(fig)
    print('wrote', f'{OUT}/{name}.png', 'slices', ys)


def hipp(tag):
    fd = feat(HIPP_MODELS[tag], 'ep_lik')
    svc, rnd = f'{fd}/svc_hipp', f'{fd}/randomise_hipp'
    ys, sc = best_grid(f'{svc}/cluster_mask_zstat1_z31_wb.nii.gz', 0)
    print(f'{tag}: grid {ys} hits {sc[0]} z > 3.1 SVC clusters, {sc[1]} voxels')
    z = f'{fd}/stats/zstat1.nii.gz'
    montage(f'hipp_eplik_svc_{tag}_z2pt3', z, f'{svc}/cluster_mask_zstat1_z23_wb.nii.gz', 0, 'z', ys)
    montage(f'hipp_eplik_svc_{tag}_z3pt1', z, f'{svc}/cluster_mask_zstat1_z31_wb.nii.gz', 0, 'z', ys)
    corrp = f'{rnd}/rand_vox_corrp_tstat1.nii.gz'
    rys = best_grid(corrp, .95, labelled=False)[0]
    m = nib.load(MASK); v = (nib.load(corrp).get_fdata() > .95) & (m.get_fdata() > 0)
    fwe_y = {int(round((m.affine @ [0, j, 0, 1])[1])) for j in range(v.shape[1]) if v[:, j, :].any()}
    if fwe_y & set(ys) or not fwe_y:   # keep the shared grid if it shows any FWE voxel (or there are none)
        rys = ys
    montage(f'hipp_eplik_randomise_{tag}', f'{rnd}/rand_tstat1.nii.gz', corrp, .95, 't', rys)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--reduced', action='store_true', help='also make the reduced-model hippocampal figures')
    ap.add_argument('--only', choices=['wholebrain', 'hipp'])
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if a.only != 'hipp':
        for args in WHOLEBRAIN:
            wholebrain(*args)
    if a.only != 'wholebrain':
        for tag in ['full'] + (['reduced'] if a.reduced else []):
            hipp(tag)
