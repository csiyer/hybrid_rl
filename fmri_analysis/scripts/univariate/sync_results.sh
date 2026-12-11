#!/bin/bash
# Copy group results from Ginsburg (run locally, from the repo root; resumable, only changed files move).
#   local  <local_dir>/<model>/ : what the report and figures need (thresholded maps, cluster/lmax tables, zstat, mask,
#                                 SVC/randomise summaries, randomise t/corrp maps, svc_hipp/ cluster masks)
#   Engram <engram_dir>/<model>/: the whole group folder minus FEAT's html/png reports and logs
# Ginsburg keeps every model flat in Group_Level_MixEff/; pass the local/Engram folder that matches the model's group
# (e.g. .../Group_Level_MixEff/other_models for other_models designs).
# usage:
#   bash fmri_analysis/scripts/univariate/sync_results.sh <local_dir> <engram_dir> <model> [<model> ...]
set -euo pipefail
[ $# -ge 3 ] || { sed -n 2,9p "$0"; exit 1; }
LOCAL=$1; ENGRAM=$2; shift 2; MODELS=("$@")
GGROUP=/burg/dslab/users/csi2108/hybrid_mri_CSI/group_analyses/Group_Level_MixEff
[ -d "$(dirname "$ENGRAM")" ] || [ -d "$(dirname "$(dirname "$ENGRAM")")" ] || { echo "Engram not mounted: $ENGRAM"; exit 1; }
SSH="ssh -o ControlPath=none -o ServerAliveInterval=15"
KEEP=(--include='*.gfeat/' --include='cope1.feat/' --include='stats/' --include='*_summary.tsv' --include='randomise_hipp/'
      --include='svc_hipp/' --include='rand_*.nii.gz' --include='thresh_zstat1*.nii.gz' --include='cluster_mask_zstat1*.nii.gz'
      --include='cluster_zstat1_*.txt' --include='lmax_zstat1_*.txt' --include='zstat1.nii.gz' --include='mask.nii.gz'
      --include='hipp_mask.nii.gz' --include='design.fsf' --exclude='*')
DROP=(--exclude='*.html' --exclude='*.png' --exclude='*.gif' --exclude='*.ppm' --exclude='logs/' --exclude='*_tmp.fsf')

for m in "${MODELS[@]}"; do
    echo "== $m"
    $SSH ginsburg "test -d $GGROUP/$m" || { echo "   not on Ginsburg, skipped"; continue; }
    mkdir -p "$LOCAL/$m" "$ENGRAM/$m"
    rsync -a "${KEEP[@]}" -e "$SSH" "ginsburg:$GGROUP/$m/" "$LOCAL/$m/"
    rsync -a "${DROP[@]}" -e "$SSH" "ginsburg:$GGROUP/$m/" "$ENGRAM/$m/"
    echo "   local $(find "$LOCAL/$m" -name 'thresh_zstat1.nii.gz' | wc -l | tr -d ' ') contrasts, Engram $(du -sh "$ENGRAM/$m" | cut -f1)"
done
