# Trial-wise episodic and incremental likelihoods from the hybrid model fit.
#
# Hybrid model (hybrid1_rl.stan, fit in data/stanfit_hybridrl). For subject s, trial t and posterior sample m:
#     eta = b1 + b2*dQ + b3*OldRed + b4*OldValRed + b5*PrevRed
#           bias  deck value  familiarity  object (card) value  previous choice
# with dQ = Q_red - Q_blue. Every measure below is a posterior mean (over m) of log p(observed choice | some predictor),
# or of a difference of two such log-probabilities. All use the same posterior samples; no model is refit.
#
# Three families (columns of the output):
#
#   1. Single models: the choice's log-probability under one source of value alone (absolute, not differences).
#      These are what the previous version of the paper used. They are on different scales, so ep - inc is not
#      interpretable with them.
#        ep_single        log p(choice | b4*OldValRed)                     object value only (no familiarity)
#        ep_single_fam    log p(choice | b3*OldRed + b4*OldValRed)         object value + familiarity; = the original
#                                                                          Ep_lik in data/hybrid_data.csv (check 2)
#        inc_single       log p(choice | b2*dQ)                            deck value only (= Stan's log_lik_inc)
#        inc_single_bias  log p(choice | b1 + b2*dQ)                       deck value + bias; = the original Inc_lik
#                                                                          in hybrid_data.csv (r = .99998)
#      The previous paper version (other_models/model1_eplik_singlemodels) used ep_single_fam and inc_single_bias.
#      ep_single and inc_single are the same without familiarity and bias.
#
#   2. Simple models (difference approach): what one value source adds to the other, with only the two values in the
#      model. The paper reports that the results are very similar with these (other_models/model1_eplik_simplemodels;
#      model4_encoding_simplemodels).
#        ep_simple        log p(choice | b2*dQ + b4*OldValRed) - log p(choice | b2*dQ)
#        inc_simple       log p(choice | b2*dQ + b4*OldValRed) - log p(choice | b4*OldValRed)
#
#   3. Full models (difference approach): what one value source adds to the full hybrid model (bias, familiarity and
#      previous choice included). THIS IS THE MAIN RESULT PRESENTED IN THE PAPER (model1_eplik and model4_encoding; since 2026-12-10).
#        ep_full          log p(choice | eta) - log p(choice | eta - b4*OldValRed)
#        inc_full         log p(choice | eta) - log p(choice | eta - b2*dQ)
#        ep_full_fam      log p(choice | eta) - log p(choice | eta - b3*OldRed - b4*OldValRed)   (familiarity removed too)
#
#   The episodic difference measures are exactly 0 on new trials (OldRed = OldValRed = 0; check 3). In the difference
#   measures, > 0 means that value source pushed toward the actual choice beyond what the rest of the model predicted.
#
# Also written: full_lik (log p(choice | eta)), ep_lik_csv (the original Ep_lik from hybrid_data.csv) and
# hybrid_vs_rl (trial-wise log-lik of the hybrid fit minus the incremental-only fit, standard_rl.stan, data/stanfit_rl;
# the two fits have their own alpha and Q, so it is not a pure episodic contribution).
#
# Legacy column names (used by make_eplik_evs.py and the EV files that the GLMs read) are written as well:
#   Ep_lik_red = ep_simple, Inc_lik_red = inc_simple, Ep_lik_alt_val = ep_full, Inc_lik_full = inc_full,
#   Ep_lik_alt = ep_full_fam, Ep_lik_famval_refit = ep_single_fam, Ep_lik_csv, Full_lik, Ep_lik_alt_model = hybrid_vs_rl.
#
# Checks (the script stops if any fails):
#   1. recomputed log_lik_ep (value only), log_lik_inc (deck only) and log_lik equal Stan's generated quantities (1e-8):
#      validates the inputs rebuilt from the csv and the subject/trial indexing;
#   2. ep_single_fam reproduces the csv's Ep_lik (to 0.05; it came from a separate run of the same model);
#   3. the episodic difference measures are exactly 0 on new trials.
#   It also reports which single-model incremental measure the csv's Inc_lik matches.
#
# usage (from fmri_analysis/):
#   Rscript scripts/univariate/evs/compute_ep_lik.R                     all measures -> data/ep_lik/ep_lik_alt.csv
#   Rscript scripts/univariate/evs/compute_ep_lik.R --out f.csv ep_simple inc_simple    only those measures -> f.csv
suppressPackageStartupMessages(library(rstan))

MEASURES <- c('ep_single', 'ep_single_fam', 'inc_single', 'inc_single_bias', 'ep_simple', 'inc_simple',
              'ep_full', 'inc_full', 'ep_full_fam', 'full_lik', 'ep_lik_csv', 'hybrid_vs_rl')
LEGACY <- c(Ep_lik_alt = 'ep_full_fam', Ep_lik_alt_val = 'ep_full', Ep_lik_alt_model = 'hybrid_vs_rl',
            Ep_lik_csv = 'ep_lik_csv', Ep_lik_famval_refit = 'ep_single_fam', Full_lik = 'full_lik',
            Inc_lik_full = 'inc_full', Ep_lik_red = 'ep_simple', Inc_lik_red = 'inc_simple')

args <- commandArgs(trailingOnly = TRUE)
out_file <- 'data/ep_lik/ep_lik_alt.csv'
if (length(args) >= 2 && args[1] == '--out') { out_file <- args[2]; args <- args[-(1:2)] }
want <- if (length(args)) args else MEASURES
bad <- setdiff(want, MEASURES); if (length(bad)) stop('unknown measure(s): ', paste(bad, collapse = ', '))
write_legacy <- length(args) == 0

d <- read.csv('data/hybrid_data.csv')
subs <- unique(d$Sub)                     # file order = Stan subject order (as in hybrid_data_stan.R)
NS <- length(subs); MT <- 300

# Stan inputs rebuilt as in _old/hybrid_reinforcement_learning/hybrid_data_stan.R
red_choice <- old_red <- old_red_val <- red_choice_prev <- array(NA_real_, c(NS, MT))
rowidx <- array(NA_integer_, c(NS, MT)); NT <- integer(NS)
for (i in 1:NS) {
  r <- which(d$Sub == subs[i]); NT[i] <- length(r)
  red_choice[i, 1:NT[i]] <- d$ChooseRed[r]
  old_red[i, 1:NT[i]] <- d$OldRed[r]                 # +-0.5 (old object on red/blue), 0 on new trials
  old_red_val[i, 1:NT[i]] <- d$OldValRed[r]          # OldRed sign * (old value - .5)
  red_choice_prev[i, 1:NT[i]] <- c(NA, d$ChooseRed[r])[1:NT[i]] - .5
  rowidx[i, 1:NT[i]] <- r
}
red_choice_prev[is.na(red_choice_prev)] <- 0
valid <- !is.na(red_choice)                           # Stan skips missed trials (choice == -1)

cat('loading hybrid fit...\n')
load('data/stanfit_hybridrl')                         # hybrid1_fit
e <- rstan::extract(hybrid1_fit, pars = c('beta', 'Q', 'log_lik_ep', 'log_lik_inc', 'log_lik'), permuted = TRUE)
rm(hybrid1_fit); invisible(gc())
cat('posterior samples:', dim(e$beta)[1], '\n')

lpmf <- function(y, eta) if (y == 1) plogis(eta, log.p = TRUE) else plogis(-eta, log.p = TRUE)   # y is a scalar

M <- sapply(MEASURES, function(x) array(NA_real_, c(NS, MT)), simplify = FALSE)
for (s in 1:NS) for (t in 1:NT[s]) if (valid[s, t]) {
  b <- e$beta[, s, ]; y <- red_choice[s, t]
  dk <- b[, 2] * (e$Q[, s, t, 2] - e$Q[, s, t, 1])     # deck value term
  fam <- b[, 3] * old_red[s, t]                        # familiarity term
  val <- b[, 4] * old_red_val[s, t]                    # object value term
  eta <- b[, 1] + dk + fam + val + b[, 5] * red_choice_prev[s, t]
  l_full <- lpmf(y, eta); l_simple <- lpmf(y, dk + val); l_val <- lpmf(y, val); l_dk <- lpmf(y, dk)
  M$ep_single[s, t] <- mean(l_val)
  M$ep_single_fam[s, t] <- mean(lpmf(y, fam + val))
  M$inc_single[s, t] <- mean(l_dk)
  M$inc_single_bias[s, t] <- mean(lpmf(y, b[, 1] + dk))
  M$ep_simple[s, t] <- mean(l_simple - l_dk)
  M$inc_simple[s, t] <- mean(l_simple - l_val)
  M$ep_full[s, t] <- mean(l_full - lpmf(y, eta - val))
  M$inc_full[s, t] <- mean(l_full - lpmf(y, eta - dk))
  M$ep_full_fam[s, t] <- mean(l_full - lpmf(y, eta - fam - val))
  M$full_lik[s, t] <- mean(l_full)
}

# check 1: recomputation reproduces Stan's own generated quantities
stan_ep <- apply(e$log_lik_ep, c(2, 3), mean); stan_inc <- apply(e$log_lik_inc, c(2, 3), mean)
stan_full_n <- colMeans(e$log_lik)
full_n <- as.vector(t(M$full_lik))[as.vector(t(valid))]   # Stan's n runs over s (outer), then t
chk <- c(ep = max(abs(M$ep_single - stan_ep)[valid]), inc = max(abs(M$inc_single - stan_inc)[valid]),
         full = max(abs(full_n - stan_full_n)))
cat('check 1, max |recomputed - Stan|:\n'); print(signif(chk, 3)); stopifnot(all(chk < 1e-8))

# check 2: the csv's Ep_lik is the familiarity + value single-model likelihood
for (i in 1:NS) M$ep_lik_csv[i, 1:NT[i]] <- d$Ep_lik[rowidx[i, 1:NT[i]]]
both <- valid & !is.na(M$ep_lik_csv)
cat(sprintf('check 2, csv Ep_lik vs ep_single_fam: max |diff| %.4f, r %.5f (vs ep_single: r %.3f)\n',
            max(abs(M$ep_lik_csv - M$ep_single_fam)[both]), cor(M$ep_lik_csv[both], M$ep_single_fam[both]),
            cor(M$ep_lik_csv[both], M$ep_single[both])))
stopifnot(max(abs(M$ep_lik_csv - M$ep_single_fam)[both]) < 0.05)
# which incremental single model the csv's Inc_lik is (reported, not enforced)
csv_inc <- array(NA_real_, c(NS, MT)); for (i in 1:NS) csv_inc[i, 1:NT[i]] <- d$Inc_lik[rowidx[i, 1:NT[i]]]
bi <- valid & !is.na(csv_inc)
cat(sprintf('csv Inc_lik vs inc_single: max |diff| %.4f, r %.5f; vs inc_single_bias: max |diff| %.4f, r %.5f\n',
            max(abs(csv_inc - M$inc_single)[bi]), cor(csv_inc[bi], M$inc_single[bi]),
            max(abs(csv_inc - M$inc_single_bias)[bi]), cor(csv_inc[bi], M$inc_single_bias[bi])))

# check 3: episodic difference measures are zero on new trials
newt <- valid & old_red == 0
for (m in c('ep_simple', 'ep_full', 'ep_full_fam')) stopifnot(max(abs(M[[m]][newt])) == 0)
cat('check 3: ep_simple, ep_full, ep_full_fam are 0 on all new trials\n')

if ('hybrid_vs_rl' %in% want) {
  cat('loading standard (incremental-only) fit...\n')
  load('data/stanfit_rl')                             # standard_fit
  ll_std <- colMeans(rstan::extract(standard_fit, pars = 'log_lik')$log_lik); rm(standard_fit); invisible(gc())
  stopifnot(length(ll_std) == length(stan_full_n))
  model_n <- stan_full_n - ll_std; n <- 0
  for (s in 1:NS) for (t in 1:NT[s]) if (valid[s, t]) { n <- n + 1; M$hybrid_vs_rl[s, t] <- model_n[n] }
  stopifnot(n == length(model_n))
}

out <- data.frame(Sub = d$Sub[rowidx[valid]], Trial = d$Trial[rowidx[valid]], OldT = d$OldT[rowidx[valid]])
for (m in want) out[[m]] <- M[[m]][valid]
if (write_legacy) for (l in names(LEGACY)) out[[l]] <- M[[LEGACY[[l]]]][valid]
out <- out[order(out$Sub, out$Trial), ]
write.csv(out, out_file, row.names = FALSE)
cat('wrote', nrow(out), 'trials,', ncol(out) - 3, 'measures to', out_file, '\n')
