# Hybrid episodic-incremental card game (jsPsych)

A browser re-implementation of the task used in the paper, adapted from
[Duncan et al. (2019)](https://psycnet.apa.org/record/2019-56925-002). The fMRI data were collected with a MATLAB
version of the task; this version follows the same design with online-study details (instructions, practice, bonus).

On each trial the participant chooses between a card from a blue and an orange deck (arrow keys, 2 s) and sees its value
($0–$1). One deck is "lucky" (mean $0.63 vs. $0.37) and the lucky deck switches every 16–24 trials. On 60% of trials one
card shows an object the participant chose 5–30 trials earlier, which is worth the same as before.

## Running it

The stimuli are not included in the repository (available on request). With them in `stimuli/`:

```bash
python3 -m http.server 8000 --directory task
```

then open <http://localhost:8000> in Chrome.

- `?fast=1` — short timings and two 30-trial blocks, for trying it out.
- `?simulate=1` — runs the whole experiment with simulated responses (no display), for checking the trial logic; the
  data are in `jsPsych.data.get()` in the browser console.

## Files

| File | What |
|---|---|
| `index.html` | loads jsPsych 8.2.1 and its plugins from unpkg, then the three scripts below |
| `params.js` | all settings: timing, block structure, deck value distributions, reversal and old-object parameters, payment |
| `functions.js` | helpers: reversal schedule, deck values, ITIs, card HTML |
| `task.js` | instructions, practice, main task (ITI → choice → confirmation → feedback), debrief, data saving |
| `stimuli/` | (not in the repo) `blue/` and `orange/objectN.jpg` cards, `feedback/<deck>/<value>.jpg`, instruction images |

## Data

Each choice trial records the trial and block number, which deck is lucky, trials since the last reversal, both
decks' objects, values and sides, whether it was an old-object trial (and the old object's deck, value and original
trial), the response and RT, the chosen deck and outcome, and whether an old-trial choice was memory-optimal.
Practice trials are labelled `*_practice`. With `params.local = true` the data are downloaded as a CSV at the end;
otherwise they are sent to [DataPipe](https://pipe.jspsych.org) (`params.datapipe_experiment_id`).

## Before running online

Set `params.local = false`, `params.iteration`, `params.prolific_redirect_link` and `params.datapipe_experiment_id`.
With the default payment settings (7% of winnings, $10 cap) most participants reach the cap; adjust
`bonus_downweighting` or `max_bonus` if needed.
