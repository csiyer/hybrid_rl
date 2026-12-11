#!/bin/bash
#SBATCH --account=dslab
#SBATCH --job-name=csi_reclust
#SBATCH --output=logs/reclust_%j.out
#SBATCH --error=logs/reclust_%j.err
#SBATCH --time=00:30:00
#SBATCH --mem=4G

# Re-cluster every group contrast of one model at a cluster-extent threshold of p < .01, at both
# voxel thresholds (z > 2.3 and z > 3.1), so the p < .05 and p < .01 results can be compared.
# Uses the zstat, cope, mask and smoothness that FEAT already wrote; nothing is refit.
# usage (from $BASEDIR):  sbatch scripts/univariate/recluster_group.sh <model>
#
# Outputs, next to FEAT's own p < .05 files in each <contrast>.gfeat/cope1.feat:
#   z > 2.3, p < .01:  thresh_zstat1_p01, cluster_mask_zstat1_p01, cluster_zstat1_std_p01.txt, lmax_zstat1_std_p01.txt
#   z > 3.1, p < .01:  the same names with _z31_p01

module load FSL/6.0.5.2

BASEDIR=/burg/dslab/users/csi2108/hybrid_mri_CSI
model=$1
model_out="$BASEDIR/group_analyses/Group_Level_MixEff/$model"
if [ -z "$model" ] || [ ! -d "$model_out" ]; then
    echo "usage: sbatch scripts/univariate/recluster_group.sh <model>  (no $model_out)"; exit 1
fi

status=0
for featdir in "$model_out"/*.gfeat/cope1.feat; do
    contrast=$(basename "$(dirname "$featdir")" .gfeat)
    if [ ! -e "$featdir/stats/smoothness" ]; then
        echo "MISSING $contrast (no group output yet)"; status=1; continue
    fi
    cd "$featdir"
    dlh=$(awk '/DLH/ {print $2}' stats/smoothness)
    vol=$(awk '/VOLUME/ {print $2}' stats/smoothness)
    for z in 2.3 3.1; do
        suffix=$([ "$z" = 2.3 ] && echo _p01 || echo _z31_p01)
        fslmaths stats/zstat1 -mas mask thresh_zstat1$suffix
        $FSLDIR/bin/cluster -i thresh_zstat1$suffix -c stats/cope1 -t $z -p 0.01 -d $dlh --volume=$vol \
            --othresh=thresh_zstat1$suffix -o cluster_mask_zstat1$suffix --connectivity=26 --mm \
            --olmax=lmax_zstat1_std$suffix.txt --scalarname=Z > cluster_zstat1_std$suffix.txt
    done
    echo "DONE $model $contrast"
done
exit $status
