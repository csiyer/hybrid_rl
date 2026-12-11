/* Helper functions */

/* Generic helpers */

function random_int_from_interval(min, max) { // min and max included
    return Math.floor(Math.random() * (max - min + 1) + min)
}

function get_random_index(arr) {
    return Math.floor(Math.random() * arr.length)
}

function array_random_sample(arr) {
    return arr[get_random_index(arr)]
}

function array_shuffle(arr) {
    for (let i = arr.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [arr[i], arr[j]] = [arr[j], arr[i]]
    }
    return arr
}

function array_average(arr) {
    return arr.length ? arr.reduce((a, b) => a + b) / arr.length : 0
}

/* Task-specific helpers */

function get_iti() {
    if (params.exponential_iti) {
        const sample = -params.exponential_iti_mean * Math.log(Math.random())
        return Math.max(sample, params.exponential_iti_min)
    }
    return params.iti
}

// trial numbers (counted from the start of the sequence) at which the lucky deck switches
function generate_reversals(n_trials) {
    const reversals = []
    let trial_count = 0
    while (true) {
        trial_count += random_int_from_interval(params.reversal_time_min, params.reversal_time_max)
        if (trial_count >= n_trials) break
        reversals.push(trial_count)
    }
    return reversals
}

// shuffled card values for each deck, e.g. dist = [1, 2], values = [0.2, 0.4] -> [0.4, 0.2, 0.4]
function generate_deck_outcomes(luck) {
    const dist = (luck === 'lucky') ? params.lucky_outcome_dist : params.unlucky_outcome_dist
    return array_shuffle(params.possible_outcomes.map((val, i) => Array(dist[i]).fill(val)).flat())
}

function generate_outcomes() {
    return { lucky: generate_deck_outcomes('lucky'), unlucky: generate_deck_outcomes('unlucky') }
}

// file name of the feedback card for a value, e.g. 0.4 -> '40.jpg'
function feedback_image(value) {
    return { 0: '0.jpg', 0.2: '20.jpg', 0.4: '40.jpg', 0.6: '60.jpg', 0.8: '80.jpg', 1: '1.jpg' }[value]
}

// two cards side by side
function two_cards_html(left_src, right_src) {
    return "<div style='width: 800px;'>" +
        "<div style='float: left;'><img src='" + left_src + "'></div>" +
        "<div style='float: right;'><img src='" + right_src + "'></div>" +
        "</div>"
}
