#!/bin/bash
# Submit FSL models end to end on Ginsburg, a few at a time so run-level outputs never fill the disk (~30-50 GB per
# model at its peak). For each model:
#   run_1st_and_sub_level.sh -> run_group_level.sh (one task per contrast) -> recluster_group.sh, hipp_svc.sh,
#   hipp_randomise.sh, cleanup_model.sh (after the re-cluster)
# Batch k+1 starts once every model in batch k has finished its cleanup (afterany, so one failed model doesn't hold
# up the rest; a failed model keeps its run-level outputs for debugging).
#
# usage (on Ginsburg, from anywhere):
#   bash scripts/univariate/submit_models.sh [--dry-run] <model> ...
#   a model is a design name in glms/ (model1_eplik) or a path below glms/ (other_models/model1_eplik_simplemodels)
#   BATCH=<n> sets models per batch (default 4)
set -euo pipefail
G=/burg/dslab/users/csi2108/hybrid_mri_CSI
GLMS=$G/scripts/univariate/glms
BATCH=${BATCH:-4}
DRY=""; [ "${1:-}" = --dry-run ] && { DRY=1; shift; }
[ $# -gt 0 ] || { sed -n 2,13p "$0"; exit 1; }
submit() { if [ -n "$DRY" ]; then echo "  sbatch $*" >&2; echo $((RANDOM + 100000)); else sbatch --parsable --kill-on-invalid-dep=yes "$@"; fi; }

for m in "$@"; do  # check everything before submitting anything
    [ -e "$GLMS/$m.fsf" ] || { echo "no $GLMS/$m.fsf"; exit 1; }
    name=$(basename "$m")
    [ ! -e "$G/group_analyses/Group_Level_MixEff/$name" ] || [ -z "$(ls -A "$G/group_analyses/Group_Level_MixEff/$name")" ] \
        || { echo "$name already has group results on Ginsburg; move them first"; exit 1; }
done

cd $G; mkdir -p logs
prev=""; batch=(); i=0
for m in "$@"; do
    name=$(basename "$m"); dir=$GLMS/$(dirname "$m")
    ncon=$(grep -c '^set fmri(conname_real' "$GLMS/$m.fsf")
    exp=(--chdir=$G --export=ALL,GLM_DIR=$dir)
    dep=(); [ -n "$prev" ] && dep=(--dependency=afterany:$prev)
    sub=$(submit "${exp[@]}" "${dep[@]}" scripts/univariate/run_1st_and_sub_level.sh $name)
    grp=$(submit "${exp[@]}" --array=0-$((ncon - 1)) --dependency=afterok:$sub scripts/univariate/run_group_level.sh $name)
    rcl=$(submit "${exp[@]}" --dependency=afterok:$grp scripts/univariate/recluster_group.sh $name)
    submit "${exp[@]}" --dependency=afterok:$grp scripts/univariate/hipp_svc.sh $name > /dev/null
    submit "${exp[@]}" --dependency=afterok:$grp scripts/univariate/hipp_randomise.sh $name > /dev/null
    cln=$(submit "${exp[@]}" --dependency=afterok:$rcl scripts/univariate/cleanup_model.sh $name)  # needs the z 3.1 re-cluster
    echo "$name: first/subject $sub, group $grp ($ncon contrasts), cleanup $cln${prev:+, after $prev}"
    batch+=($cln); i=$((i + 1))
    if (( i % BATCH == 0 )); then prev=$(IFS=:; echo "${batch[*]}"); batch=(); fi
done
