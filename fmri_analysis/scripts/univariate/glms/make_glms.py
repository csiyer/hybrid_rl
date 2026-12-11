"""Build the derived first-level designs (other_models/) from the four final designs.

The final designs in this folder (model1_eplik ... model4_encoding) are frozen: they are the record of what was run
and are not generated here. (They were originally built from earlier base designs by
archive/glms/fsl/make_glms_until_2026-12-09.py, in the gitignored repo-root archive/.) Every design below is derived
from one of them: it can drop EVs, swap the EV file behind an EV, rename EVs and append EVs (copying the settings of
an existing EV). Contrasts are rebuilt from EV titles, and every contrast gets a sign-flipped partner ("neg_<name>"),
because FEAT only tests z > 0. Positive contrasts come first, so cope numbers 1..n are the positive contrasts in the
order listed. See docs/GLMS.md for what each model is.

Run:  python scripts/univariate/glms/make_glms.py [model ...]   (no arguments = every model)
"""
import re, sys
from pathlib import Path

GLM_DIR = Path(__file__).parent
SUBDIRS = ['.', 'other_models']


def fsf_path(name, subdir=None):
    if subdir is not None:
        return GLM_DIR / subdir / f'{name}.fsf'
    for d in SUBDIRS:
        if (GLM_DIR / d / f'{name}.fsf').exists():
            return GLM_DIR / d / f'{name}.fsf'
    raise FileNotFoundError(name)


OUTCOME = {'title': 'outcome', 'file': 'FBpay', 'template': 'fb'}  # settings copied from the fb EV

# model 1 contrasts, in the order of model1_eplik.fsf (cope numbers); EV2 "choice" is every trial, so EV1 (choice_oldt)
# alone is the old > new effect
EPLIK1 = [('inc_lik', {'inc_lik': 1}), ('ep_lik', {'ep_lik': 1}), ('ep-inc', {'ep_lik': 1, 'inc_lik': -1}),
          ('eplik_enc', {'fb_eplik_enc': 1}), ('old-new', {'choice_oldt': 1}), ('outcome', {'outcome': 1}),
          ('pe', {'pe': 1})]

MODEL4 = [('ep_lik_enc', {'fb_ep_lik_enc': 1}), ('revt_new', {'revt_new': 1}), ('revt_old', {'revt_old': 1}),
          ('revt_new-old', {'revt_new': 1, 'revt_old': -1}), ('revtxep_lik_enc', {'revtxep_lik_enc': 1}),
          ('revtxoutcome', {'revtxpay_new': 1}), ('outcomexep_lik_enc', {'pay_newxep_lik_enc': 1}),
          ('revtxoutcomexep_lik_enc', {'revtxpay_newxep_lik_enc': 1}), ('new-old', {'fb_newt': 1}),
          ('outcome', {'fb_pay': 1})]
M4_ENC = ['fb_ep_lik_enc', 'revtxep_lik_enc', 'pay_newxep_lik_enc', 'revtxpay_newxep_lik_enc']


def m4_files(v):
    """model 4's ep_lik_enc EVs for ep_lik version v (red = simple, altval = full model, eplik = single models)."""
    return dict(zip(M4_ENC, [f'FB_enc_{v}_c', f'FB_revTxenc_{v}_c', f'FB_payxenc_{v}_c', f'FB_revTxpayxenc_{v}_c']))


MODELS = {
    # ---- other_models/: informative models not reported as main results (docs/GLMS.md)
    'model1_eplik_simplemodels': {
        'src': 'model1_eplik', 'dir': 'other_models', 'contrasts': EPLIK1,
        'files': {'inc_lik': 'choice_inclik_red', 'ep_lik': 'choice_eplik_red', 'fb_eplik_enc': 'FB_eplik_enc_red'}},
    'model1_oldnew_simple': {
        'src': 'model3_values', 'dir': 'other_models', 'drop': ['qchose', 'oldval', 'qchoseXoldval', 'pe'],
        'contrasts': [('old', {'choice_oldt': 1}), ('new', {'choice_newt': 1}),
                      ('old-new', {'choice_oldt': 1, 'choice_newt': -1})]},
    'model3_value_no_interaction': {
        'src': 'model3_values', 'dir': 'other_models', 'drop': ['qchoseXoldval', 'pe'], 'add': [OUTCOME],
        'contrasts': [('qchose', {'qchose': 1}), ('oldval', {'oldval': 1}), ('outcome', {'outcome': 1})]},
    'model3_values_outcome': {
        'src': 'model3_values', 'dir': 'other_models', 'files': {'pe': 'FBpay'}, 'titles': {'pe': 'outcome'},
        'contrasts': [('qchose', {'qchose': 1}), ('oldval', {'oldval': 1}), ('qchoseXoldval', {'qchoseXoldval': 1}),
                      ('outcome', {'outcome': 1})]},
    'model3_values_encrevt': {
        'src': 'model3_values', 'dir': 'other_models', 'drop': ['qchoseXoldval', 'pe', 'oldval'],
        'add': [OUTCOME,
                {'title': 'oldval', 'file': 'choice_oldval_c', 'template': 'oldval'},
                {'title': 'encrevt', 'file': 'choice_encrevT_c', 'template': 'oldval'},
                {'title': 'oldvalxencrevt', 'file': 'choice_oldvalxencrevT_c', 'template': 'oldval'}],
        'contrasts': [('oldval', {'oldval': 1}), ('encrevt', {'encrevt': 1}), ('oldvalxencrevt', {'oldvalxencrevt': 1}),
                      ('qchose', {'qchose': 1}), ('outcome', {'outcome': 1})]},
    'model4_encoding_simplemodels': {
        'src': 'model4_encoding', 'dir': 'other_models', 'files': m4_files('red'), 'contrasts': MODEL4},
    'model4_encoding_singlemodels': {
        'src': 'model4_encoding_simplemodels', 'dir': 'other_models', 'files': m4_files('eplik'), 'contrasts': MODEL4},
}


def split_blocks(lines):
    ev_start = next(i for i, l in enumerate(lines) if l.startswith('# EV 1 title'))
    con_start = next(i for i, l in enumerate(lines) if l.startswith('# Contrast & F-tests mode'))
    blocks, cur = {}, None
    for l in lines[ev_start:con_start]:
        m = re.match(r'# EV (\d+) title', l)
        if m:
            cur = int(m.group(1))
            blocks[cur] = []
        blocks[cur].append(l)
    return lines[:ev_start], blocks, lines[con_start:]


def title_of(block):
    return re.search(r'"(.*)"', next(l for l in block if l.startswith('set fmri(evtitle'))).group(1)


def settings(block):
    """Per-EV settings without ortho / interaction lines."""
    out = [l for l in block if not re.search(r'Orthogonalise EV|ortho\d+\.\d+|nteractions', l)]
    while out and out[-1] == '':
        out.pop()
    return out


def renumber(lines, old, new):
    s = '\n'.join(lines)
    s = re.sub(rf'\(EV {old}\)', f'(EV {new})', s)
    s = re.sub(rf'# EV {old} title', f'# EV {new} title', s)
    s = re.sub(rf'fmri\(([a-z_]+?){old}\)', lambda m: f'fmri({m.group(1)}{new})', s)
    return s.split('\n')


def set_file(block, ev_file):
    return [re.sub(r'EV_files/[^/"]+_runXXRUNXX\.txt', f'EV_files/{ev_file}_runXXRUNXX.txt', l)
            if l.startswith('set fmri(custom') else l for l in block]


def contrast_lines(contrasts, titles, real_col, n_real):
    out = []
    for kind, width in (('real', n_real), ('orig', len(titles))):
        for ci, (name, weights) in enumerate(contrasts, start=1):
            vec = [0] * width
            for ev, w in weights.items():
                k = titles.index(ev)
                vec[(real_col[k] if kind == 'real' else k + 1) - 1] = float(w)
            out += [f'# Display images for contrast_{kind} {ci}', f'set fmri(conpic_{kind}.{ci}) 1', '',
                    f'# Title for contrast_{kind} {ci}', f'set fmri(conname_{kind}.{ci}) "{name}"', '']
            for e, v in enumerate(vec, start=1):
                out += [f'# Real contrast_{kind} vector {ci} element {e}',
                        f'set fmri(con_{kind}{ci}.{e}) {v if v else 0}', '']
    n = len(contrasts)
    out += ['# Contrast masking - use >0 instead of thresholding?', 'set fmri(conmask_zerothresh_yn) 0', '']
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if i != j:
                out += [f'# Mask real contrast/F-test {i} with real contrast/F-test {j}?',
                        f'set fmri(conmask{i}_{j}) 0', '']
    out += ['# Do contrast masking at all?', 'set fmri(conmask1_1) 0', '']
    return out


def fix(block, renames, double_gamma):
    """Rename the EV if asked; with double_gamma, give it the double-gamma HRF (csi_model3's rt EV had FSL's gamma;
    designs added from 2026-12-08 on use double-gamma throughout, the designs that ran before keep what they had)."""
    t = title_of(block)
    if t in renames:
        block = [re.sub(r'(evtitle\d+\)) ".*"', rf'\1 "{renames[t]}"', l) for l in block]
    if double_gamma and any(re.match(r'set fmri\(convolve\d+\) 2$', l) for l in block):
        block = [re.sub(r'(set fmri\(convolve\d+\)) 2$', r'\1 3', l) for l in block
                 if not re.match(r'(set fmri\(gamma(sigma|delay)\d+\)|# Gamma (sigma|delay))', l)]
    return block


def build(dst_name, spec):
    src_name = spec['src']
    src_path = fsf_path(src_name)
    header, blocks, tail = split_blocks(src_path.read_text().split('\n'))
    by_title = {title_of(b): i for i, b in blocks.items()}
    drop, add, files = spec.get('drop', []), spec.get('add', []), spec.get('files', {})
    renames = spec.get('titles', {})
    dg = spec.get('double_gamma', False)
    for t in drop + list(files) + list(renames):
        assert t in by_title, f'{t} not in {src_name}'

    if not drop and not add:
        # same EVs: keep blocks verbatim (incl. ortho and interaction settings)
        new_blocks = [blocks[i] for i in sorted(blocks)]
        new_blocks = [fix(set_file(b, files[title_of(b)]) if title_of(b) in files else b, renames, dg) for b in new_blocks]
        ev_out = [l for b in new_blocks for l in b]
    else:
        keep = [i for i in sorted(blocks) if title_of(blocks[i]) not in drop]
        for i in keep:  # interactions reference other EVs by number; not handled when renumbering
            assert f'set fmri(shape{i}) 4' not in blocks[i], f'EV {i} is an interaction; handle explicitly'
        new_blocks = [renumber(settings(blocks[old]), old, new) for new, old in enumerate(keep, start=1)]
        new_blocks = [fix(set_file(b, files[title_of(b)]) if title_of(b) in files else b, renames, dg) for b in new_blocks]
        for ev in add:
            tmpl = by_title[ev['template']]
            b = renumber(settings(blocks[tmpl]), tmpl, len(new_blocks) + 1)
            b = [re.sub(r'(evtitle\d+\)) ".*"', rf'\1 "{ev["title"]}"', l) for l in b]
            new_blocks.append(fix(set_file(b, ev['file']), {}, dg))
        n_ev = len(new_blocks)
        ev_out = []
        for i, b in enumerate(new_blocks, start=1):
            ev_out += b + ['']
            for j in range(n_ev + 1):
                ev_out += [f'# Orthogonalise EV {i} wrt EV {j}', f'set fmri(ortho{i}.{j}) 0', '']

    titles = [title_of(b) for b in new_blocks]
    derivs = [any(re.match(rf'set fmri\(deriv_yn{i}\) 1', l) for l in b) for i, b in enumerate(new_blocks, 1)]
    real_col, c = [], 1  # first real (design-matrix) column of each EV
    for d in derivs:
        real_col.append(c)
        c += 2 if d else 1
    n_real = c - 1

    contrasts = list(spec['contrasts'])
    contrasts += [(f'neg_{name}', {ev: -w for ev, w in weights.items()}) for name, weights in spec['contrasts']]

    mode_hdr = tail[:tail.index('') + 1]  # contrast-mode header lines
    after_mask = tail.index('# Do contrast masking at all?') + 3  # skip the comment, setting and blank line
    con_out = mode_hdr + contrast_lines(contrasts, titles, real_col, n_real) + tail[after_mask:]

    hdr = '\n'.join(header).replace(f'/{src_name}.feat', f'/{dst_name}.feat')
    for key, val in (('evs_orig', len(titles)), ('evs_real', n_real),
                     ('ncon_orig', len(contrasts)), ('ncon_real', len(contrasts))):
        hdr = re.sub(rf'set fmri\({key}\) \d+', f'set fmri({key}) {val}', hdr)

    fsf_path(dst_name, spec.get('dir')).write_text('\n'.join([hdr] + ev_out + con_out))
    print(f'{dst_name}: {len(titles)} EVs {titles}\n    contrasts {[c[0] for c in contrasts]}')


if __name__ == '__main__':
    for name in sys.argv[1:] or MODELS:
        build(name, MODELS[name])
