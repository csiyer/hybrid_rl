var params = {

    // running mode
    local: true,                 // true: warn that this is a local copy and save data to a local CSV instead of DataPipe
    iteration: 'testing',        // prefix of the saved data file
    prolific_redirect_link: 'https://www.google.com',  // replace with the study's Prolific completion link
    datapipe_experiment_id: '',  // DataPipe (https://pipe.jspsych.org) experiment ID, used when local is false

    background: 'white',
    text_color: 'black',

    // payment
    total_completion_time: 20,   // minutes (shown to participants)
    base_pay: 6.00,              // $
    max_bonus: 10.00,            // $
    bonus_downweighting: 0.07,   // participants earn 7% of their total winnings

    // structure
    n_trials_per_block: 80,
    n_blocks: 4,
    n_practice_trials: 5,

    // timing (ms)
    choice_time: 2000,
    feedback_time: 1000,
    iti: 1500,
    // fMRI version: exponentially distributed ITI, mean 4 s, minimum 1.5 s
    exponential_iti: false,
    exponential_iti_min: 1500,
    exponential_iti_mean: 4000,

    // deck values
    possible_outcomes: [0, 0.2, 0.4, 0.6, 0.8, 1],  // $
    lucky_outcome_dist: [2, 3, 4, 5, 6, 7],         // number of cards of each value in the lucky deck (mean $0.63)
    unlucky_outcome_dist: [7, 6, 5, 4, 3, 2],       // ... and in the unlucky deck (mean $0.37)

    // reversals: the lucky deck switches every 16-24 trials
    reversal_time_min: 16,
    reversal_time_max: 24,

    // old (repeated) objects
    old_trial_proportion: 0.6,   // Duncan et al.: 0.5; set to 0 for no episodic information
    old_delay_min: 5,            // trials since the object was first chosen
    old_delay_max: 30,

    n_objects: 665,              // stimuli/{blue,orange}/object<1..n_objects>.jpg
}

params.n_trials_total = params.n_blocks * params.n_trials_per_block  // 320
// Duncan et al. (2019): 348 trials in 3 blocks; Nicholas et al. (2022): 320 trials in 4 blocks; fMRI study: 300 trials in 5 runs

// quick test run: add ?fast=1 to the URL for short timings and two short blocks
if (new URLSearchParams(window.location.search).get('fast') === '1') {
    Object.assign(params, { choice_time: 1000, feedback_time: 300, iti: 200, n_blocks: 2, n_trials_per_block: 30, n_practice_trials: 3 })
    params.n_trials_total = params.n_blocks * params.n_trials_per_block
}
