#!/bin/bash
#SBATCH --account=dslab
#SBATCH --job-name=csi_fmri
#SBATCH --output=logs/%A_%a.out
#SBATCH --error=logs/%A_%a.err
#SBATCH --time=3:00:00
#SBATCH --mem=16G
#SBATCH --cpus-per-task=4
#SBATCH --array=0-30  # 31 valid subjects (index-based)

module load FSL/6.0.5.2

BASEDIR=/burg/dslab/users/csi2108/hybrid_mri_CSI
# get subject number for this job 
SUBJECTS=(2 4 5 6 7 8 9 10 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34)
SUBJ_ID=$(printf "%02d" ${SUBJECTS[$SLURM_ARRAY_TASK_ID]})
SUBJ_DIR="$BASEDIR/TCST0$SUBJ_ID"

echo "Processing subject: $SUBJ_ID"

# usage: sbatch run_1st_and_sub_level.sh [model]
# with a model name (e.g. model3_values), run only that GLM; otherwise run every final model*.fsf in glms/.
# Designs elsewhere (glms/other_models/): sbatch --export=ALL,GLM_DIR=<dir> run_1st_and_sub_level.sh <model>
GLM_DIR=${GLM_DIR:-$BASEDIR/scripts/univariate/glms}
EXCLUSIONS=$BASEDIR/scripts/univariate/exclusions.txt   # runs left out of a model (model-prefix subject run)
excluded() {  # excluded <model> <run>
    awk -v m="$1" -v s="$SUBJ_ID" -v r="$2" '!/^#/ && NF==3 && index(m,$1)==1 && $2==s && $3==r {f=1} END {exit !f}' "$EXCLUSIONS"
}
if [ -n "$1" ]; then
    FSFS=("$GLM_DIR/$1.fsf")
else
    FSFS=($GLM_DIR/model*.fsf)
fi

### FIRST LEVEL
for FSF in "${FSFS[@]}"; do
    model=$(basename "$FSF" .fsf)
    for rundir in "$SUBJ_DIR"/hybrid_r?; do
        r=$(echo "$rundir" | grep -oP 'hybrid_r[1-5]' | cut -c9) # Extract run number
        if excluded "$model" "$r"; then
            echo "Subject $SUBJ_ID, run $r is excluded from $model (exclusions.txt) - skipping..."
        elif [ -e "$BASEDIR"/behavior/"$SUBJ_ID"_output/EV_files/FB_pe_run"$r".txt ]; then
            if [ -e "$SUBJ_DIR/hybrid_r$r/$model.feat/thresh_zstat1.nii.gz" ]; then
                echo "Already completed subject $SUBJ_ID, run $r - skipping..."
            else
                echo "Running GLM $model for subject $SUBJ_ID, run $r"
                bash $BASEDIR/scripts/univariate/run_1st_level.sh $FSF $SUBJ_ID $r
            fi
        else 
            echo "No behavioral files for subject $SUBJ_ID, run $r - skipping..."
        fi
    done

    ### SUBJECT LEVEL
    fsf=$(realpath "$BASEDIR/scripts/univariate/glms/subject_fixed_effects.fsf")
    sub=$SUBJ_ID

    output="$BASEDIR/group_analyses/Subject_Level_FixEff/${model}_${SUBJ_ID}.gfeat"
    if [ -e $output/cope1.feat/stats/zstat1.nii.gz ]; then
        echo Fixed effects model already run for sub $sub, located at $output

    else

        ### copy reg files from preprocessing output to lower level dirs
        for r in "$BASEDIR"/TCST0"$sub"/hybrid_r?/preproc_6mm_6del_100s_mc.feat/reg/; do
            run_id=$(basename "$(dirname "$(dirname "$r")")") # "hybrid_r1" e.g.
            [ -d "$BASEDIR/TCST0$sub/$run_id/$model.feat" ] || continue  # run excluded from this model

            rm -rf "$BASEDIR/TCST0$sub/$run_id/$model.feat/reg/"
            # copy the reg directory from preprocessing
            cp -R "$r" "$BASEDIR/TCST0$sub/$run_id/$model.feat/reg" # copy reg files
            # replace a few with the bravo outputs
            yes | cp "$BASEDIR/TCST0$sub/structural/bravo.anat/T1_to_MNI_lin.mat" "$BASEDIR/TCST0$sub/$run_id/$model.feat/reg/highres2standard.mat"
            yes | cp "$BASEDIR/TCST0$sub/structural/bravo.anat/T1_to_MNI_nonlin_field.nii.gz" "$BASEDIR/TCST0$sub/$run_id/$model.feat/reg/highres2standard_warp.nii.gz"
            yes | cp $(realpath "$BASEDIR/../mri_utils/MNI152_T1_2mm_brain.nii.gz") "$BASEDIR/TCST0$sub/$run_id/$model.feat/reg/standard.nii.gz"
            updatefeatreg "$BASEDIR/TCST0$sub/$run_id/$model.feat/" # update other files in the reg folder
        done
            
        ## the runs this model was fit on (subject 17 has no run 4; exclusions.txt can leave runs out)
        runs=()
        for d in "$BASEDIR"/TCST0"$sub"/hybrid_r?/"$model".feat; do
            [ -d "$d" ] && runs+=($(basename "$(dirname "$d")" | cut -c9))
        done
        run_count=${#runs[@]}
        expected_runs=$([ "$sub" = 17 ] && echo 4 || echo 5)
        expected_runs=$((expected_runs - $(awk -v m="$model" -v s="$sub" '!/^#/ && NF==3 && index(m,$1)==1 && $2==s' "$EXCLUSIONS" | wc -l)))
        if [ "$run_count" -ne "$expected_runs" ]; then
            echo "ERROR: $model has $run_count first-level runs for sub $sub (expected $expected_runs)" >&2
            exit 1
        fi
        ## calculate how many contrast inputs
        cope_count=$(ls $BASEDIR/TCST0$sub/hybrid_r${runs[0]}/$model.feat/stats/cope[0-9]*.nii.gz 2>/dev/null | wc -l)

        ## make template FSF file: the template's 5 hard-coded inputs are removed and one input per run is added
        TMP_FSF="$BASEDIR/group_analyses/Subject_Level_FixEff/${sub}_${model}_tmp.fsf"
        sed -e "s:XXSUBXX:${sub}:g" \
            -e "s:XXMODELXX:${model}:g" \
            -e "s:XXVOLSXX:${run_count}:g" \
            -e "s:XXCONTRASTSXX:${cope_count}:g" \
            -e '/^set feat_files(/d' -e '/^set fmri(evg[0-9]*\.1)/d' -e '/^set fmri(groupmem\.[0-9]*)/d' \
            $fsf > "$TMP_FSF"
        i=0
        for r in "${runs[@]}"; do
            i=$((i + 1))
            printf 'set feat_files(%d) "%s"\nset fmri(evg%d.1) 1.0\nset fmri(groupmem.%d) 1\n' \
                $i "$BASEDIR/TCST0$sub/hybrid_r$r/$model.feat" $i $i >> "$TMP_FSF"
        done

        ## run the analysis
        feat $TMP_FSF;

        ## remove template fsf and reg files
        rm -f $TMP_FSF;
        rm -rf "$BASEDIR"/TCST0"$sub"/hybrid_r?/"$model".feat/reg/
        if [ ! -e $output/cope1.feat/stats/zstat1.nii.gz ]; then
            echo "ERROR: subject-level model failed for $model, sub $sub" >&2
            exit 1
        fi
    fi
done