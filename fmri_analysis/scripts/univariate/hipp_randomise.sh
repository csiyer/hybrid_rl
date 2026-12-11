#!/bin/bash
#SBATCH --account=dslab
#SBATCH --job-name=hipp_rand
#SBATCH --output=logs/hipp_rand_%j.out
#SBATCH --time=12:00:00
#SBATCH --mem=8G
# Hippocampal small-volume correction by permutation: one-sample t, sign flipping, 5000 permutations, on the 31
# subject copes that each group folder keeps (<contrast>.gfeat/cope1.feat/filtered_func_data). Needs no rerun of the
# first, subject or group level.
#
# Mask: bilateral hippocampus (masks/bl_hipp_prob > 0.5, inside the group mask; 933 voxels). Inference: voxelwise FWE
# (-x, maximum t over the hippocampus). This is stricter than the cluster-level GRF test of hipp_svc.sh.
# Output, per contrast: <contrast>.gfeat/cope1.feat/randomise_hipp/ (mask, rand_tstat1, rand_vox_corrp_tstat1 = 1 - p)
# and one row per contrast in <model>/randomise_hipp_summary.tsv (max t, minimum FWE p, voxels at FWE p < .05).
#
# usage (from $BASEDIR):  sbatch scripts/univariate/hipp_randomise.sh <model>
module load FSL/6.0.5.2
set -euo pipefail
B=/burg/dslab/users/csi2108/hybrid_mri_CSI
m=$1
NPERM=${NPERM:-5000}
G=$B/group_analyses/Group_Level_MixEff/$m
[ -d "$G" ] || { echo "no $G"; exit 1; }
OUT=$G/randomise_hipp_summary.tsv
echo -e "contrast\tn_vox\tmax_t\tmin_p_fwe_vox\tn_p05_fwe_vox" > "$OUT"

for fd in $G/*.gfeat/cope1.feat; do
  c=$(basename $(dirname $fd) .gfeat); s=$fd/randomise_hipp; mkdir -p $s
  fslmaths $B/masks/bl_hipp_prob -thr 0.5 -bin -mas $fd/mask $s/mask
  [ "$(fslval $fd/filtered_func_data dim4)" -eq 31 ] || { echo "$c: expected 31 copes"; exit 1; }
  randomise -i $fd/filtered_func_data -o $s/rand -1 -m $s/mask -n $NPERM -x > $s/randomise.log
  nv=$(fslstats $s/mask -V | awk '{print $1}')
  maxt=$(fslstats $s/rand_tstat1 -k $s/mask -R | awk '{print $2}')
  pv=$(fslstats $s/rand_vox_corrp_tstat1 -k $s/mask -R | awk '{printf "%.4f", 1-$2}')   # corrp maps hold 1 - p
  nv05=$(fslstats $s/rand_vox_corrp_tstat1 -k $s/mask -l 0.95 -V | awk '{print $1}')
  echo -e "$c\t$nv\t$maxt\t$pv\t$nv05" >> "$OUT"
done
echo DONE
