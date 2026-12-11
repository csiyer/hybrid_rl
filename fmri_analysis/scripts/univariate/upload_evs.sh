#!/bin/bash
# Copy locally built EVs (fmri_analysis/data/ev_files/) to Ginsburg's behavior/<sub>_output/EV_files/, and sync the
# scripts. Run locally, from anywhere.
#   fixes_2026-12-08/  corrected versions of existing EVs (make_new_evs.py, 2026-12-08: submem missed trials, subject 13
#                      trial 61). These overwrite the Ginsburg copies; the replaced files are kept in
#                      behavior_pre_2026-12-08/ on Ginsburg. The locker's originals are not touched.
#   ep_lik_v2/ encoding/ followup/   new EVs (make_eplik_evs.py, make_enc_evs.py, make_revt_evs.py); new files only,
#                      nothing on Ginsburg is overwritten. Re-running after a rebuild that changed existing files needs
#                      --update-built (then those are overwritten too, with the same backup).
#   scripts            fmri_analysis/scripts/ -> Ginsburg scripts/ (no deletions on Ginsburg; replaced files go to
#                      scripts_backup/pre_<date>/, remove that once checked)
# usage:  bash fmri_analysis/scripts/univariate/upload_evs.sh [--dry-run] [--update-built]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); FA=$(cd "$HERE/../.." && pwd)
G=/burg/dslab/users/csi2108/hybrid_mri_CSI
SSH="ssh -o ControlPath=none -o ServerAliveInterval=15"
DRY=""; UPD=""
for a in "$@"; do case $a in --dry-run) DRY=-n ;; --update-built) UPD=1 ;; *) sed -n 2,13p "$0"; exit 1 ;; esac; done
STAMP=$(date +%Y-%m-%d)

rsync -a $DRY --itemize-changes --exclude '*.csv' --backup --backup-dir="$G/behavior_pre_2026-12-08" -e "$SSH" \
    "$FA/data/ev_files/fixes_2026-12-08/" "ginsburg:$G/behavior/" | { grep -c '^<f' || true; } | sed 's/^/fixes: files sent: /'
for d in ep_lik_v2 encoding followup; do
    if [ -n "$UPD" ]; then flags=(--checksum --backup --backup-dir="$G/behavior_pre_$STAMP"); else flags=(--ignore-existing); fi
    rsync -a $DRY --itemize-changes --exclude '*.csv' "${flags[@]}" -e "$SSH" "$FA/data/ev_files/$d/" "ginsburg:$G/behavior/" \
        | { grep -c '^<f' || true; } | sed "s/^/$d: files sent: /"
done
rsync -a $DRY --backup --backup-dir="$G/scripts_backup/pre_$STAMP" --exclude '__pycache__/' --exclude '.DS_Store' -e "$SSH" \
    "$FA/scripts/" "ginsburg:$G/scripts/" --itemize-changes | { grep -v '^\.' || true; } | sed 's/^/scripts: /' | head -50
