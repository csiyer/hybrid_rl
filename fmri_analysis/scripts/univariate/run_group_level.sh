#!/bin/bash
#SBATCH --account=dslab
#SBATCH --job-name=csi_group
#SBATCH --output=logs/group_%A_%a.out
#SBATCH --error=logs/group_%A_%a.err
#SBATCH --time=02:00:00
#SBATCH --mem=8G
#SBATCH --cpus-per-task=2

# Group-level FLAME1 mixed effects for one model, one array task per contrast.
# usage (from $BASEDIR):  sbatch --array=0-<ncontrasts-1> scripts/univariate/run_group_level.sh <model>
#
# FEAT thresholds clusters at z > 2.3, p < .05 (group_mixed_effects.fsf). Afterwards the same
# zstat is re-clustered at z > 3.1, p < .05 with FEAT's smoothness estimates; those outputs
# carry a _z31 suffix (thresh_zstat1_z31, cluster_mask_zstat1_z31, cluster_zstat1_std_z31.txt,
# lmax_zstat1_std_z31.txt) next to FEAT's own z 2.3 outputs.

module load FSL/6.0.5.2

BASEDIR=/burg/dslab/users/csi2108/hybrid_mri_CSI
model=$1
fsf=$(realpath "$BASEDIR/scripts/univariate/glms/group_mixed_effects.fsf")
GLM_DIR=${GLM_DIR:-$BASEDIR/scripts/univariate/glms}
model_fsf="$GLM_DIR/$model.fsf"

if [ -z "$model" ] || [ ! -e "$model_fsf" ]; then
    echo "usage: sbatch --array=0-N run_group_level.sh <model>  (no $model_fsf)"; exit 1
fi

# contrast names, in cope order, from the first-level design
contrast_names=($(grep '^set fmri(conname_real' "$model_fsf" | sed -E 's/.*"(.*)"/\1/'))
i=$SLURM_ARRAY_TASK_ID
if (( i >= ${#contrast_names[@]} )); then
    echo "No contrast $i for $model (${#contrast_names[@]} contrasts)"; exit 0
fi
contrast=${contrast_names[$i]}
cope_num=$((i + 1))

model_out="$BASEDIR/group_analyses/Group_Level_MixEff/$model"
mkdir -p "$model_out"
featdir="$model_out/$contrast.gfeat/cope1.feat"
echo "Model $model, contrast $cope_num: $contrast"

if [ -e "$featdir/cluster_zstat1_std.txt" ]; then
    echo "Group analysis already run for $model $contrast"
else
    rm -rf "$model_out/$contrast.gfeat"  # partial output from a failed run
    TMP_FSF="$model_out/${contrast}_tmp.fsf"
    sed -e "s:XXMODELXX:${model}:g" \
        -e "s:XXCONTRASTXX:${contrast}:g" \
        -e "s:XXCOPENUMXX:${cope_num}:g" \
        $fsf > "$TMP_FSF"
    feat "$TMP_FSF"
    rm -f "$TMP_FSF"
fi

# re-cluster at z > 3.1 (same procedure FEAT uses at 2.3)
if [ -e "$featdir/stats/smoothness" ] && [ ! -e "$featdir/cluster_zstat1_std_z31.txt" ]; then
    cd "$featdir"
    dlh=$(awk '/DLH/ {print $2}' stats/smoothness)
    vol=$(awk '/VOLUME/ {print $2}' stats/smoothness)
    fslmaths stats/zstat1 -mas mask thresh_zstat1_z31
    $FSLDIR/bin/cluster -i thresh_zstat1_z31 -c stats/cope1 -t 3.1 -p 0.05 -d $dlh --volume=$vol \
        --othresh=thresh_zstat1_z31 -o cluster_mask_zstat1_z31 --connectivity=26 --mm \
        --olmax=lmax_zstat1_std_z31.txt --scalarname=Z > cluster_zstat1_std_z31.txt
fi

if [ -e "$featdir/cluster_zstat1_std.txt" ] && [ -e "$featdir/cluster_zstat1_std_z31.txt" ]; then
    echo "DONE $model $contrast"
else
    echo "FAILED $model $contrast"; exit 1
fi
