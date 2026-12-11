"""Univariate results report: final models, chosen inference per contrast. Reads fmri_analysis/data/Group_Level_MixEff and the
figures in fmri_analysis/figures (made by make_univariate_figs.py), and writes fmri_analysis/univariate_report.html (tables,
figures, links to the NIfTI maps and FSLeyes commands).

usage (repo root):  python3 fmri_analysis/scripts/univariate/make_univariate_report.py
"""
import os, re, html, xml.etree.ElementTree as ET
import numpy as np, pandas as pd, nibabel as nib

FA = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # fmri_analysis/
R = os.path.join(FA, 'data', 'Group_Level_MixEff')
FIGS = os.path.join(FA, 'figures')
OUT_DIR = FA   # links in the page are relative to the folder the html is written to
FSL = os.environ.get('FSLDIR', os.path.expanduser('~/fsl'))

# ---------- atlas lookup for peak labels ----------
def _atlas(img, xml):
    labels = {int(l.get('index')) + 1: l.text.strip() for l in ET.parse(xml).getroot().iter('label')}
    im = nib.load(img); return im.get_fdata().astype(int), np.linalg.inv(im.affine), labels
CORT = _atlas(f'{FSL}/data/atlases/HarvardOxford/HarvardOxford-cort-maxprob-thr25-2mm.nii.gz', f'{FSL}/data/atlases/HarvardOxford-Cortical.xml')
SUB = _atlas(f'{FSL}/data/atlases/HarvardOxford/HarvardOxford-sub-maxprob-thr25-2mm.nii.gz', f'{FSL}/data/atlases/HarvardOxford-Subcortical.xml')

CEREB = _atlas(f'{FSL}/data/atlases/Cerebellum/Cerebellum-MNIfnirt-maxprob-thr25-2mm.nii.gz', f'{FSL}/data/atlases/Cerebellum_MNIfnirt.xml')
CORT0 = _atlas(f'{FSL}/data/atlases/HarvardOxford/HarvardOxford-cort-maxprob-thr0-2mm.nii.gz', f'{FSL}/data/atlases/HarvardOxford-Cortical.xml')


def region(x, y, z):
    out = []
    for data, inv, labels in (SUB, CORT):
        i, j, k = np.round(inv @ [x, y, z, 1])[:3].astype(int)
        v = data[i, j, k] if all(0 <= a < s for a, s in zip((i, j, k), data.shape)) else 0
        name = labels.get(v, '')
        if name and 'Cerebral' not in name: out.append(name)
    side = 'L' if x < 0 else 'R'
    if not out:  # not cortical/subcortical: cerebellum (FSL cerebellar atlas, FNIRT, 25%)
        data, inv, labels = CEREB
        i, j, k = np.round(inv @ [x, y, z, 1])[:3].astype(int)
        name = labels.get(data[i, j, k], '') if all(0 <= a < s for a, s in zip((i, j, k), data.shape)) else ''
        if name: return 'Cerebellum ' + name.replace('Left ', 'L ').replace('Right ', 'R ').replace('Vermis ', 'vermis ')
    if not out:  # below 25% in every structure: most likely cortical label, marked ~
        data, inv, labels = CORT0
        i, j, k = np.round(inv @ [x, y, z, 1])[:3].astype(int)
        name = labels.get(data[i, j, k], '')
        if name: return f'{side} ~{name}'
    if out: return f'{side} ' + ' / '.join(dict.fromkeys(n.replace('Left ', '').replace('Right ', '') for n in out))
    data, inv, labels = SUB   # white matter (excluded above) or outside every atlas
    i, j, k = np.round(inv @ [x, y, z, 1])[:3].astype(int)
    wm = all(0 <= a < s for a, s in zip((i, j, k), data.shape)) and 'White' in labels.get(data[i, j, k], '')
    return f'{side} white matter' if wm else f'{side} (outside atlas)'


MNI = f'{FSL}/data/standard/MNI152_T1_2mm_brain.nii.gz'
WL = '-wl -24 -22 -16'   # open centred on the left hippocampus
Z = {'z23': ('', 2.3, 'z > 2.3'), 'z31': ('_z31', 3.1, 'z > 3.1')}


# ---------- reading results ----------
def tsv(mdir, f):
    p = f'{mdir}/{f}'
    return pd.read_csv(p, sep='\t').set_index('contrast') if os.path.exists(p) else None

def feat(mdir, c): return f'{mdir}/{c}.gfeat/cope1.feat'

def hipp_mask(mdir, c):
    for p in [f'{feat(mdir, c)}/randomise_hipp/mask.nii.gz', f'{R}/model1_eplik/ep_lik.gfeat/cope1.feat/randomise_hipp/mask.nii.gz']:
        if os.path.exists(p): return p

def fmt_p(p):
    if pd.isna(p): return '–'
    return '<.001' if p < 0.001 else f'{p:.3f}'.lstrip('0')

def rel(p): return html.escape(os.path.relpath(p, OUT_DIR))
REPO = os.path.dirname(FA)
def q(p):
    """Path for a shell command run from the repo root: repo files relative, FSL files via $FSLDIR (no home paths)."""
    p = os.path.realpath(p)
    if p.startswith(os.path.realpath(FSL) + os.sep):
        return '"$FSLDIR' + p[len(os.path.realpath(FSL)):] + '"'
    return "'" + os.path.relpath(p, REPO) + "'"
def esc(x): return html.escape(str(x))


# ---------- tables ----------
def hipp_table(mdir, contrasts, svc=True):
    rh, sv = tsv(mdir, 'randomise_hipp_summary.tsv'), tsv(mdir, 'svc_hipp_summary.tsv')
    h = ('<table class="t"><tr><th>Contrast</th><th>max t</th><th>voxelwise FWE p</th><th>voxels p &lt; .05</th>'
         + ('<th>SVC peak z</th><th>peak (mm)</th><th>SVC clusters<br>z &gt; 2.3 / z &gt; 3.1</th>' if svc else '') + '</tr>')
    for c in contrasts:
        r = rh.loc[c] if rh is not None and c in rh.index else None
        cells = [f'<td class="c">{esc(c)}</td>']
        if r is not None:
            sig = r.min_p_fwe_vox < .05
            cells += [f'<td>{r.max_t:.2f}</td>', f'<td class="{"sig" if sig else ""}">{fmt_p(r.min_p_fwe_vox)}</td>',
                      f'<td>{int(r.n_p05_fwe_vox)}</td>']
        else: cells += ['<td>–</td>'] * 3
        if svc:
            s = sv.loc[c] if sv is not None and c in sv.index else None
            if s is not None:
                x, y, z = map(int, str(s.peak_mm).split(','))
                n23, n31 = int(s.clusters_z23_wb), int(s.clusters_z31_wb)
                cells += [f'<td>{s.peak_z:.2f}</td>', f'<td>[{x}, {y}, {z}] <span class="reg">{esc(region(x, y, z))}</span></td>',
                          f'<td class="{"sig" if n23 or n31 else ""}">{n23} / {n31}</td>']
            else: cells += ['<td>–</td>'] * 3
        h += '<tr>' + ''.join(cells) + '</tr>'
    return h + '</table>'

def cluster_table(mdir, c, thr):
    suf, _, lab = Z[thr]
    f = f'{feat(mdir, c)}/cluster_zstat1_std{suf}.txt'
    d = pd.read_csv(f, sep='\t') if os.path.exists(f) else None
    if d is None or not len(d):
        return f'<p class="null">No clusters were significant in the whole-brain analysis ({lab}, cluster p &lt; .05).</p>'
    d = d.sort_values('Cluster Index', ascending=False)   # FSL numbers clusters by size: largest first
    lf = f'{feat(mdir, c)}/lmax_zstat1_std{suf}.txt'
    lm = pd.read_csv(lf, sep='\t').iloc[:, :5] if os.path.exists(lf) else None
    h = ('<table class="t"><tr><th>Region (Harvard–Oxford)</th><th>voxels</th><th>cluster p</th><th>peak z</th>'
         '<th>MNI x, y, z</th></tr>')
    for _, r in d.iterrows():
        x, y, z = int(r['Z-MAX X (mm)']), int(r['Z-MAX Y (mm)']), int(r['Z-MAX Z (mm)'])
        p = float(r['P'])
        ps = '&lt; 1e-16' if p < 1e-16 else (f'{p:.1e}' if p < .001 else f'{p:.3f}')
        top = region(x, y, z)
        h += (f'<tr class="pk"><td>{esc(top)}</td><td>{int(r.Voxels):,}</td><td>{ps}</td><td>{r["Z-MAX"]:.2f}</td>'
              f'<td>{x}, {y}, {z}</td></tr>')
        if lm is not None:   # sub-peaks: strongest local maxima in other regions, up to 3
            key = lambda t: t.replace('~', '')
            seen = {key(top)}
            sub = lm[lm.iloc[:, 0] == r['Cluster Index']].sort_values(lm.columns[1], ascending=False)
            n = 0
            for _, m in sub.iterrows():
                sx, sy, sz = int(m.iloc[2]), int(m.iloc[3]), int(m.iloc[4])
                reg = region(sx, sy, sz)
                if key(reg) in seen: continue
                seen.add(key(reg)); n += 1
                h += (f'<tr class="subpk"><td>{esc(reg)}</td><td></td><td></td><td>{m.iloc[1]:.2f}</td>'
                      f'<td>{sx}, {sy}, {sz}</td></tr>')
                if n == 3: break
    return h + '</table>'


# ---------- map links and FSLeyes commands ----------
def cmd_block(cmd):
    c = esc(cmd)
    return (f'<div class="cmd"><button onclick="cp(this)">Copy FSLeyes command</button><code hidden>{c}</code>'
            f'<details><summary>show</summary><code>{c}</code></details></div>')

def thresh_cmd(mdir, c, thr):
    suf, lo, _ = Z[thr]
    parts = ['fsleyes', WL, q(MNI), '-n MNI152',
             q(f'{feat(mdir, c)}/thresh_zstat1{suf}.nii.gz'), f'-n {c}_{thr} -cm red-yellow -dr {lo} 6 -cr {lo} 100']
    m = hipp_mask(mdir, c)
    if m: parts += [q(m), '-n hipp_mask --overlayType mask --outline -mc 0.3 0.8 1']
    return ' '.join(parts) + ' &'

def unthresh_cmd(mdir, c):
    parts = ['fsleyes', WL, q(MNI), '-n MNI152', q(f'{feat(mdir, c)}/stats/zstat1.nii.gz'),
             f'-n {c}_z -cm red-yellow -un -nc blue-lightblue -dr 2.3 6 -cr 2.3 100']
    m = hipp_mask(mdir, c)
    if m: parts += [q(m), '-n hipp_mask --overlayType mask --outline -mc 0.3 0.8 1']
    return ' '.join(parts) + ' &'

def files(mdir, c, thr):
    suf, _, lab = Z[thr]
    fd = feat(mdir, c)
    L = [(f'{fd}/thresh_zstat1{suf}.nii.gz', f'{lab} map'), (f'{fd}/cluster_zstat1_std{suf}.txt', 'cluster table'),
         (f'{fd}/stats/zstat1.nii.gz', 'unthresholded z'), (hipp_mask(mdir, c), 'hippocampal mask'), (fd, 'folder')]
    return '<p class="files">Files: ' + ' · '.join(f'<a href="{rel(p)}">{t}</a>' for p, t in L if p and os.path.exists(p)) + '</p>'

def wb(mdir, c, thr='z31', title=None):
    """Whole-brain cluster table, files and FSLeyes command for one contrast."""
    lab = Z[thr][2]
    h = f'<h4>{esc(title or c)} <span class="lab">whole brain, {lab}, cluster p &lt; .05</span></h4>' + cluster_table(mdir, c, thr)
    if os.path.exists(f'{feat(mdir, c)}/thresh_zstat1{Z[thr][0]}.nii.gz'):
        h += files(mdir, c, thr) + cmd_block(thresh_cmd(mdir, c, thr))
    return h

def all_maps(mdir):
    cs = sorted(os.path.basename(g)[:-6] for g in __import__('glob').glob(f'{mdir}/*.gfeat'))
    cs = [c for c in cs if not c.startswith('neg_')] + [c for c in cs if c.startswith('neg_')]
    rows = ''.join(f'<div class="maprow"><span class="c">{esc(c)}</span><a href="{rel(feat(mdir, c) + "/stats/zstat1.nii.gz")}">z map</a>'
                   f'{cmd_block(unthresh_cmd(mdir, c))}</div>' for c in cs)
    return ('<h3>All contrasts: unthresholded z maps</h3><p class="note">MNI152 brain, unthresholded z (|z| ≥ 2.3 shown; '
            'red positive, blue negative) and the hippocampal mask (outline).</p>' + rows)


# ---------- figures (fmri_analysis/figures, from make_univariate_figs.py) ----------
def fig(name, caption):
    p = os.path.join(FIGS, f'{name}.png')
    if not os.path.exists(p):
        return f'<p class="null">Figure {esc(name)}.png not made yet (make_univariate_figs.py).</p>'
    return (f'<figure><img src="{rel(p)}" alt="{esc(caption)}"><figcaption><span class="c">{esc(name)}.png</span> · '
            f'{caption}</figcaption></figure>')

HIPP_FIGS = lambda tag: (
    fig(f'hipp_eplik_svc_{tag}_z2pt3', 'FLAME z in the hippocampal mask; outline: z &gt; 2.3 SVC clusters.')
    + fig(f'hipp_eplik_svc_{tag}_z3pt1', 'FLAME z; outline: z &gt; 3.1 SVC clusters.')
    + fig(f'hipp_eplik_randomise_{tag}', 'randomise t; outline: voxelwise FWE p &lt; .05 (shown on the 6 mm grid that '
          'contains the FWE voxels when the shared grid has none).'))


# ---------- page ----------
def section(sid, title, body, level=2):
    return (f'<details open class="sec l{level}" id="{sid}"><summary><h{level}>{title}</h{level}></summary>'
            f'<div class="body">{body}</div></details>')

def missing(path):
    return f'<p class="null">Results not available yet ({esc(path)}).</p>'

def model1(path, tag):
    mdir = f'{R}/{path}'
    if not os.path.isdir(mdir): return missing(path)
    b = '<h3>Hippocampus</h3>' + hipp_table(mdir, ['ep_lik', 'ep-inc'])
    if tag == 'full' or os.path.exists(os.path.join(FIGS, f'hipp_eplik_svc_{tag}_z3pt1.png')):
        b += HIPP_FIGS(tag)
    b += '<h3>Whole brain</h3>'
    if tag == 'full':
        b += fig('wholebrain_m1_eplik_3pt1', 'ep_lik, z &gt; 3.1, cluster p &lt; .05; hippocampal mask outlined.')
    b += wb(mdir, 'ep_lik') + wb(mdir, 'ep-inc')
    b += '<h3>Other contrasts</h3>'
    b += '<h4>eplik_enc <span class="lab">hippocampus</span></h4>' + hipp_table(mdir, ['eplik_enc'])
    b += wb(mdir, 'inc_lik') + wb(mdir, 'outcome') + wb(mdir, 'pe')
    b += '<h4>neg_old-new <span class="lab">hippocampus</span></h4>' + hipp_table(mdir, ['neg_old-new']) + wb(mdir, 'neg_old-new')
    return b + all_maps(mdir)

def model2():
    mdir = f'{R}/model2_memopt'
    b = '<h3>Hippocampus</h3>' + hipp_table(mdir, ['mem'])
    b += '<h3>Whole brain</h3>' + wb(mdir, 'mem')
    b += '<h3>Other contrasts</h3><h4>submem <span class="lab">hippocampus</span></h4>' + hipp_table(mdir, ['submem']) + wb(mdir, 'submem')
    b += '<h4>outcome <span class="lab">hippocampus</span></h4>' + hipp_table(mdir, ['outcome']) + wb(mdir, 'outcome')
    return b + all_maps(mdir)

def model3():
    mdir = f'{R}/model3_values'
    b = '<h3>Whole brain</h3>' + fig('wholebrain_m3_qchosen_2pt3', 'qchose, z &gt; 2.3, cluster p &lt; .05; hippocampal mask outlined.')
    b += wb(mdir, 'qchose', 'z23', 'qchose: Q value of the chosen deck') + wb(mdir, 'qchose', 'z31', 'qchose: Q value of the chosen deck')
    b += OLDVAL_NOTE + wb(mdir, 'oldval', 'z31', 'oldval: value of the old card')
    return b + all_maps(mdir)

OLDVAL_NOTE = ('<div class="callout"><b>NOTE:</b> The old card value contrast (oldval) looks for mean effects of old card '
               'value during retrieval choice. This mirrors an analysis we do in the multivariate pipeline: trying to read '
               'out card value during retrieval choice from multivoxel patterns in the hippocampus (and vmPFC). There, we do '
               'not find evidence either in RSA (using Pearson correlations, which will ignore mean differences as in this '
               'univariate analysis) and decoding (which could see univariate effects). The same logic applies to our card '
               'value at reward feedback (outcome) contrasts, where we see robust hippocampal univariate effects here, as '
               'well as above-chance decoding and reward-value RSA.</div>')

def model4():
    mdir = f'{R}/model4_encoding'
    if not os.path.isdir(mdir): return missing('model4_encoding')
    b = '<h3>Hippocampus</h3>' + hipp_table(mdir, ['ep_lik_enc', 'revt_new', 'revt_old', 'revt_new-old', 'revtxep_lik_enc',
                                                   'revtxoutcome', 'revtxoutcomexep_lik_enc'])
    b += ('<h3>Whole brain</h3>' + fig('wholebrain_m4_new-old_3pt1', 'new-old, z &gt; 3.1, cluster p &lt; .05; hippocampal mask outlined.')
          + wb(mdir, 'new-old') + wb(mdir, 'outcome'))
    return b + all_maps(mdir)

CSS = """
:root{--bg:#fff;--fg:#1d1d1f;--mut:#6e6e73;--line:#e5e5ea;--soft:#f5f5f7;--acc:#0a66c2;--sig:#e3f4e6;--sigfg:#1b6b2f}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;color:var(--fg);background:var(--bg)}
nav{position:fixed;top:0;left:0;bottom:0;width:230px;padding:28px 18px;border-right:1px solid var(--line);background:var(--soft);overflow-y:auto}
nav b{display:block;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);margin-bottom:12px}
nav a{display:block;color:var(--fg);text-decoration:none;padding:4px 8px;border-radius:6px;font-size:13.5px}
nav a:hover{background:#e8e8ed}nav a.sub{padding-left:22px;color:var(--mut);font-size:13px}
main{margin-left:230px;padding:32px 44px 80px;max-width:1180px}
h1{font-size:24px;margin:0 0 6px}.lead{color:var(--mut);margin:0 0 22px}
details.sec{border-top:1px solid var(--line);padding:6px 0}details.sec>summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:8px}
details.sec>summary::-webkit-details-marker{display:none}details.sec>summary::before{content:"▸";color:var(--mut);transition:transform .15s}
details.sec[open]>summary::before{transform:rotate(90deg)}
summary h2{font-size:19px;margin:10px 0}summary h3{font-size:16px;margin:8px 0}
details.l3{margin-left:4px;border-top:1px dashed var(--line)}
.body{padding:0 0 10px 18px}
h3{font-size:15px;margin:22px 0 8px}h4{font-size:13.5px;margin:18px 0 6px}
.lab{font-weight:400;color:var(--mut);font-size:12.5px;margin-left:6px}
table.t{border-collapse:collapse;margin:4px 0 8px;font-size:13px}
table.t th{text-align:left;font-weight:600;color:var(--mut);font-size:12px;border-bottom:1px solid var(--line);padding:5px 12px 5px 0}
table.t td{padding:5px 12px 5px 0;border-bottom:1px solid var(--soft);vertical-align:top}
td.c,span.c{font-family:ui-monospace,Menlo,monospace;font-size:12.5px}
tr.subpk td{color:var(--mut);font-size:12.5px;border-bottom:none;padding-top:1px;padding-bottom:1px}tr.subpk td:first-child{padding-left:16px}
td.sig{background:var(--sig);color:var(--sigfg);font-weight:600;padding-left:6px}
.reg{color:var(--mut)}.null{color:var(--mut);font-style:italic;margin:4px 0 8px}.note{color:var(--mut);font-size:13px}
.callout{border-left:3px solid var(--acc);background:var(--soft);padding:10px 14px;margin:14px 0;font-size:13.5px;line-height:1.5;border-radius:0 6px 6px 0}
.files{font-size:12.5px;margin:4px 0}
figure{margin:10px 0 16px}figure img{max-width:100%;height:auto;display:block;border:1px solid var(--soft)}figcaption{color:var(--mut);font-size:12.5px;margin-top:4px}a{color:var(--acc)}
.cmd{display:inline-flex;gap:8px;align-items:center;margin:2px 0 10px}.cmd details summary{cursor:pointer;color:var(--mut);font-size:12px}
.cmd details code{display:block;white-space:pre-wrap;word-break:break-all;font-size:11px;background:var(--soft);padding:8px;border-radius:6px;margin-top:4px;max-width:900px}
button{font:12px -apple-system,sans-serif;border:1px solid var(--line);background:#fff;border-radius:6px;padding:3px 9px;cursor:pointer}button:hover{background:var(--soft)}
.maprow{display:flex;gap:14px;align-items:center;border-bottom:1px solid var(--soft);padding:2px 0}.maprow .c{width:230px}.maprow .cmd{margin:2px 0}
dl{display:grid;grid-template-columns:170px 1fr;gap:4px 14px;font-size:13px;margin:8px 0 0}dt{font-weight:600}dd{margin:0;color:#3a3a3c}
.paper{font-family:"Times New Roman",Times,serif;font-size:12pt;color:#000}.paper .pcap{font-size:12pt;font-weight:bold;margin:18pt 0 4pt}
.paper table{border-collapse:collapse;font-size:10pt}.paper th,.paper td{text-align:left;padding:1pt 8pt 1pt 0;border:none;color:#000;font-weight:normal}
.paper tr:first-child th{border-top:1px solid #000;border-bottom:1px solid #000;font-weight:bold}.paper tr:last-child td{border-bottom:1px solid #000}
.paper td:not(:first-child),.paper th:not(:first-child){white-space:nowrap}.paper tr.subpk td{font-size:10pt;color:#000}.paper tr.subpk td:first-child{padding-left:14pt;font-style:italic}.paper .pnote{font-size:10pt;margin:4pt 0 0}
@media (max-width:800px){nav{display:none}main{margin-left:0;padding:20px 16px}}
"""

PAPER = [('Table 1. Whole-brain clusters for episodic likelihood at choice (model 1, ep_lik), z &gt; 3.1, cluster p &lt; .05.', 'model1_eplik', 'ep_lik', 'z31'),
         ('Table 2. Whole-brain clusters for new &gt; old objects at feedback (model 4, new-old), z &gt; 3.1, cluster p &lt; .05.', 'model4_encoding', 'new-old', 'z31'),
         ('Table 3. Whole-brain clusters for the Q value of the chosen deck (model 3, qchose), z &gt; 2.3, cluster p &lt; .05.', 'model3_values', 'qchose', 'z23')]
PAPER_NOTE = 'Regions labeled with Harvard-Oxford 25% probability atlas. Indented rows include local peaks in other regions within the cluster.'

def paper_tables():
    """Tables for the manuscript: Times New Roman (captions 12 pt, tables and notes 10 pt); select and paste into the document."""
    b = '<p class="note">Formatted for the manuscript. Select a table with its caption and note, copy, and paste into Google Docs.</p><div class="paper">'
    for cap, mod, c, thr in PAPER:
        tb = (cluster_table(f'{R}/{mod}', c, thr).replace(' class="t"', '')
              .replace('Region (Harvard–Oxford)', 'Region').replace('MNI x, y, z', 'Peak MNI (x, y, z)'))
        b += f'<p class="pcap">{cap}</p>{tb}<p class="pnote">{PAPER_NOTE}</p>'
    return b + '</div>'

JS = """function cp(b){const t=b.nextElementSibling.textContent;const done=()=>{b.textContent='Copied';setTimeout(()=>b.textContent='Copy FSLeyes command',1200)};
if(navigator.clipboard){navigator.clipboard.writeText(t).then(done,()=>fb(t,done))}else fb(t,done)}
function fb(t,done){const a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove();done()}
document.addEventListener('click',e=>{const a=e.target.closest('nav a');if(!a)return;let el=document.querySelector(a.getAttribute('href'));
while(el){if(el.tagName==='DETAILS')el.open=true;el=el.parentElement}});"""

def build():
    nav = [('m1', 'Model 1: likelihoods', [('m1a', '1a. Full models'), ('m1b', '1b. Reduced models')]),
           ('m2', 'Model 2: memory-optimal', []), ('m3', 'Model 3: values', []), ('m4', 'Model 4: encoding', []), ('tables', 'Paper tables', [])]
    navh = '<nav><b>Univariate results</b><a href="#methods">Methods</a>' + ''.join(
        f'<a href="#{i}">{t}</a>' + ''.join(f'<a class="sub" href="#{j}">{u}</a>' for j, u in subs) for i, t, subs in nav) + '</nav>'
    P = ['<h1>Univariate results</h1><p class="lead">Hybrid incremental–episodic task. FSL FEAT, FLAME 1 group level, n = 31.</p>']
    P.append(section('methods', 'Methods', """<dl>
<dt>Hippocampus</dt><dd>Bilateral hippocampus, Harvard–Oxford &gt; 50% (933 voxels).</dd>
<dt>Voxelwise FWE</dt><dd>randomise within the hippocampus (one-sample t, 5,000 sign flips), FWE-corrected p for the peak voxel.</dd>
<dt>SVC</dt><dd>FLAME z map within the hippocampus, clustered at z &gt; 2.3 and z &gt; 3.1, cluster p &lt; .05 (GRF, hippocampal volume). Number of significant clusters.</dd>
<dt>Whole brain</dt><dd>FLAME z map, clusters at z &gt; 3.1 (unless noted), cluster p &lt; .05. Peaks labelled with Harvard–Oxford (max-prob 25%; ~ = nearest cortical label; cerebellum from FSL's cerebellar atlas); indented rows are sub-peaks of the cluster above in other regions (up to 3).</dd>
<dt>FSLeyes commands</dt><dd>Run from the repo root (paths are relative to it; the template uses <code>$FSLDIR</code>).</dd>
<dt>Figures</dt><dd>From <code>scripts/univariate/make_univariate_figs.py</code> (in <code>figures/</code>). All neurological (L on the left). Whole brain: thresholded z, 0–6. Hippocampus: coronal slices on a uniform 6 mm grid.</dd>
<dt>FSLeyes</dt><dd>Commands open the MNI152 2 mm brain, the map and the hippocampal mask (outline); paste into a terminal. Green cells: p &lt; .05.</dd></dl>"""))
    m1 = ('<p>Parametric episodic (<code>ep_lik</code>, old-trial choices) and incremental (<code>inc_lik</code>, all choices) likelihood at choice, '
          'from the hybrid model η = b1 + b2·ΔQ + b3·familiarity + b4·card value + b5·previous choice. Each is the log-likelihood of the choice '
          'with minus without that value term.</p>')
    m1 += section('m1a', '1a. Full models <span class="lab">main · model1_eplik</span>',
                  '<p class="note">Values removed from the full model η.</p>' + model1('model1_eplik', 'full'), 3)
    m1 += section('m1b', '1b. Reduced models <span class="lab">card + deck values only · other_models/model1_eplik_simplemodels</span>',
                  '<p class="note">Model with only b2·ΔQ + b4·card value.</p>' + model1('other_models/model1_eplik_simplemodels', 'reduced'), 3)
    P.append(section('m1', 'Model 1: episodic and incremental likelihood', m1))
    P.append(section('m2', 'Model 2: memory-optimal choices <span class="lab">model2_memopt</span>',
        '<p><code>mem</code>: old-trial choices that followed (+1) vs. went against (−1) the remembered card value, controlling for deck value. '
        '<code>submem</code>: feedback when the object was first seen, later memory-optimal minus non-optimal.</p>' + model2()))
    P.append(section('m3', 'Model 3: values <span class="lab">model3_values</span>',
        '<p>Value signals at choice: <code>qchose</code>, Q value of the chosen deck; <code>oldval</code>, value of the old card. '
        'PE at feedback. No hippocampal hypothesis.</p>' + model3()))
    P.append(section('m4', 'Model 4: encoding <span class="lab">model4_encoding</span>',
        '<p>Feedback when an object is first seen: later episodic use (<code>ep_lik_enc</code>, full model), trials since reversal '
        '(<code>revt</code>, new and old objects) and outcome, with their interactions, centred within run.</p>' + model4()))
    P.append(section('tables', 'Paper tables', paper_tables()))
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Univariate results</title><style>{CSS}</style><script>{JS}</script></head><body>{navh}<main>' + '\n'.join(P) + '</main></body></html>')
    out = os.path.join(OUT_DIR, 'univariate_report.html')
    open(out, 'w').write(page)
    print('wrote', out)

if __name__ == '__main__':
    build()
