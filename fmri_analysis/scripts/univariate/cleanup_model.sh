#!/bin/bash
#SBATCH --account=dslab
#SBATCH --job-name=csi_cleanup
#SBATCH --output=logs/cleanup_%j.out
#SBATCH --error=logs/cleanup_%j.err
#SBATCH --time=00:30:00
#SBATCH --mem=1G

# Delete run- and subject-level outputs for one model once every group contrast is complete
# (FEAT z 2.3 outputs and the z 3.1 re-cluster). Group results are kept.
# The group cope1.feat/filtered_func_data holds every subject's subject-level cope (one volume
# per subject, in the order of group_mixed_effects.fsf), which hipp_randomise.sh uses.
# usage (from $BASEDIR):  sbatch scripts/univariate/cleanup_model.sh <model>

module load FSL/6.0.5.2

BASEDIR=/burg/dslab/users/csi2108/hybrid_mri_CSI
model=$1
GLM_DIR=${GLM_DIR:-$BASEDIR/scripts/univariate/glms}
model_fsf="$GLM_DIR/$model.fsf"
[ -n "$model" ] && [ -e "$model_fsf" ] || { echo "usage: cleanup_model.sh <model>"; exit 1; }

contrast_names=($(grep '^set fmri(conname_real' "$model_fsf" | sed -E 's/.*"(.*)"/\1/'))
for contrast in "${contrast_names[@]}"; do
    d="$BASEDIR/group_analyses/Group_Level_MixEff/$model/$contrast.gfeat/cope1.feat"
    for f in stats/zstat1.nii.gz filtered_func_data.nii.gz cluster_zstat1_std.txt cluster_zstat1_std_z31.txt; do
        [ -e "$d/$f" ] || { echo "Missing $d/$f -- not cleaning up $model"; exit 1; }
    done
    n=$(fslnvols "$d/filtered_func_data.nii.gz")
    [ "$n" = 31 ] || { echo "$d/filtered_func_data has $n volumes, expected 31 -- not cleaning up"; exit 1; }
done

echo "All ${#contrast_names[@]} group contrasts complete for $model; removing run- and subject-level outputs"
du -sch "$BASEDIR"/TCST0*/hybrid_r?/"$model".feat "$BASEDIR"/group_analyses/Subject_Level_FixEff/"$model"_??.gfeat 2>/dev/null | tail -1
rm -rf "$BASEDIR"/TCST0*/hybrid_r?/"$model".feat
rm -rf "$BASEDIR"/group_analyses/Subject_Level_FixEff/"$model"_??.gfeat
echo "Done"
