#!/bin/bash
#SBATCH --account=dslab
#SBATCH --job-name=hipp_svc
#SBATCH --output=logs/hipp_svc_%j.out
#SBATCH --time=00:30:00
#SBATCH --mem=4G
# Hippocampal small-volume correction (SVC) for every group contrast of one model.
# Replaces misc/hipp_small_volume_correction.sh, which masked with the whole-brain mask and used the whole-brain
# VOLUME, so it wasn't a small-volume correction.
#
# Search volume: bilateral hippocampus, masks/bl_hipp_prob > 0.5 (= Harvard-Oxford > 50%), inside the group mask.
# For each contrast, in <contrast>.gfeat/cope1.feat/svc_hipp/:
#   cluster-level SVC: the zstat masked to the hippocampus, clustered at z > 2.3 and z > 3.1, corrected p < .05 by GRF
#     with the hippocampal VOLUME, using two smoothness estimates:
#       wb   DLH of the whole-brain fit (FEAT's stats/smoothness); the usual choice, stable
#       roi  DLH re-estimated inside the hippocampus (smoothest on res4d); noisier on a small mask
#   (The voxel-level GRF threshold this script used to report, ptoz -g over the hippocampal resels, kept only the 3D
#   term of the Euler characteristic and was too lenient for a ~3-resel region; it was removed on 2026-12-08.
#   Use hipp_randomise.sh for voxel-level (permutation) small-volume correction.)
# One row per contrast goes to <model>/svc_hipp_summary.tsv.
#
# usage (from $BASEDIR):  sbatch scripts/univariate/hipp_svc.sh csi_model3
module load FSL/6.0.5.2
set -euo pipefail
B=/burg/dslab/users/csi2108/hybrid_mri_CSI
m=$1
G=$B/group_analyses/Group_Level_MixEff/$m
OUT=$G/svc_hipp_summary.tsv
echo -e "contrast\thipp_vox\tpeak_z\tpeak_mm\tdlh_wb\tdlh_roi\tresels_wb\tresels_roi\tclusters_z23_wb\tclusters_z23_roi\tclusters_z31_wb\tclusters_z31_roi" > $OUT
for fd in $G/*.gfeat/cope1.feat; do
  c=$(basename $(dirname $fd) .gfeat); s=$fd/svc_hipp; mkdir -p $s
  fslmaths $B/masks/bl_hipp_prob -thr 0.5 -bin -mas $fd/mask $s/hipp_mask
  nv=$(fslstats $s/hipp_mask -V | awk '{print $1}')
  fslmaths $fd/stats/zstat1 -mas $s/hipp_mask $s/zstat1_hipp
  smoothest -d $(cat $fd/stats/dof) -r $fd/stats/res4d -m $s/hipp_mask > $s/smoothness_roi
  dlh_wb=$(awk '/DLH/{print $2}' $fd/stats/smoothness); dlh_roi=$(awk '/DLH/{print $2}' $s/smoothness_roi)
  # RESELS of the hippocampus = volume / (FWHM_x*FWHM_y*FWHM_z in voxels); for the wb estimate use the whole-brain FWHM
  res_wb=$(awk -v n=$nv '/FWHMvoxel/{print n/($2*$3*$4)}' $fd/stats/smoothness)
  res_roi=$(awk -v n=$nv '/FWHMvoxel/{print n/($2*$3*$4)}' $s/smoothness_roi)
  read pz <<< "$(fslstats $s/zstat1_hipp -k $s/hipp_mask -R | awk '{print $2}')"
  vx=$(fslstats $s/zstat1_hipp -k $s/hipp_mask -x)
  pmm=$(echo $vx | awk '{print 90-2*$1","2*$2-126","2*$3-72}')
  ncl=()
  for t in 2.3 3.1; do
    for k in wb roi; do
      dlh=$dlh_wb; [ $k = roi ] && dlh=$dlh_roi
      tag=z${t/./}_$k
      cluster -i $s/zstat1_hipp -t $t -p 0.05 -d $dlh --volume=$nv --mm --connectivity=26 \
        --othresh=$s/thresh_zstat1_$tag -o $s/cluster_mask_zstat1_$tag --olmax=$s/lmax_zstat1_$tag.txt \
        -c $fd/stats/cope1 > $s/cluster_zstat1_$tag.txt
      ncl+=($(($(wc -l < $s/cluster_zstat1_$tag.txt) - 1)))
    done
  done
  echo -e "$c\t$nv\t$pz\t$pmm\t$dlh_wb\t$dlh_roi\t$res_wb\t$res_roi\t${ncl[0]}\t${ncl[1]}\t${ncl[2]}\t${ncl[3]}" >> $OUT
done
echo DONE
