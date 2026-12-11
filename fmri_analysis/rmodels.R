# All R models for the hybrid RL fMRI paper.
#   BEHAVIOR: glmer models; save_coefs() writes data/glmer_*.csv for the interaction
#             plots in behavior.ipynb.
#   NEURAL:   RSA mixed models (lmerMultiMember); writes data/rmodels_results.rds and
#             data/rmodels_results.csv (estimate, se, df, t, p) for the coefficient
#             plots in neural_patterns.ipynb.
# Run from anywhere; all paths are absolute.

library(lmerTest)        # load BEFORE lmerMultiMember to get df and p-values
library(lmerMultiMember)
library(lme4)
library(dplyr)
library(Matrix)
library(rstan)
library(loo)

DATA_DIR <- 'data'   # relative to fmri_analysis/ (run from there, e.g. Rscript rmodels.R)
BIDS_DIR <- '/Volumes/shohamy-locker/chris/hybrid_mri_bids'


############################### BEHAVIORAL DATA ###############################

data <- read.csv(file.path(DATA_DIR, 'hybrid_data.csv'))

data$RevT_c <- data$RevT - 12
data$EncRevT_c <- data$EncRevT - 12
data$ObjPP_c <- data$ObjPP - 0.5
data$PP_c <- data$PP - 0.5
data$oneback_choosered_contrast <- ifelse(dplyr::lag(data$ChooseRed) == 1, 1, -1)
data$oneback_outcome_red <- data$oneback_choosered_contrast * data$PP_c
data$logRT <- log(data$RT)
data$OldValRed_c <- data$OldValRed - 0.5
data$Q_red_c <- data$Q_red - 0.5

# save fixed effects + vcov of a model so behavior.ipynb can plot it in python
save_coefs <- function(model, name) {
  out <- data.frame(term = names(fixef(model)), estimate = unname(fixef(model)),
                    as.matrix(vcov(model)), check.names = FALSE)
  write.csv(out, file.path(DATA_DIR, paste0('glmer_', name, '.csv')), row.names = FALSE)
}

###################################### Incremental / Episodic
model_incep <- glmer(ChooseRed ~ OldValRed_c + Q_red_c + (1 + OldValRed_c + Q_red_c | Sub),
                     data = data, family = binomial)
summary(model_incep)

###################################### RL model comparison (LOO)
fit <- load(file.path(DATA_DIR, 'stanfit_rl'))
log_lik_standard <- extract_log_lik(standard_fit)
looc_standard <- loo(log_lik_standard, cores = 4)
print(looc_standard)

fit2 <- load(file.path(DATA_DIR, 'stanfit_hybridrl'))
log_lik_hybrid <- extract_log_lik(hybrid1_fit)
looc_hybrid <- loo(log_lik_hybrid, cores = 4)
print(looc_hybrid)

###################################### RT
model_rt <- lmer(logRT ~ ObjPP_c + Q_diff + (1 + ObjPP_c + Q_diff | Sub), data = data)
summary(model_rt)

###################################### Reversal interactions (plotted in behavior.ipynb)
model_feedback <- glmer(ChooseRed ~ oneback_outcome_red * RevT_c + (1 + oneback_outcome_red + RevT_c | Sub),
                        data = data, family = binomial)
summary(model_feedback)
save_coefs(model_feedback, 'feedback')

data %>%
  filter(!is.na(oneback_outcome_red), !is.na(RevT_c)) %>%
  group_by(Sub) %>%
  summarise(
    sd_oneback = sd(oneback_outcome_red),
    sd_RevT = sd(RevT_c),
    sd_interaction = sd(oneback_outcome_red * RevT_c)
  )

model_encoding <- glmer(OldObjC ~ ObjPP_c * EncRevT_c + (1 + ObjPP_c | Sub),
                        data = data, family = binomial)
summary(model_encoding)
save_coefs(model_encoding, 'encoding')

model_retrieval <- glmer(OldObjC ~ ObjPP_c * RevT_c + (1 + ObjPP_c | Sub),
                         data = data, family = binomial)
summary(model_retrieval)

###################################### Reversal learning
model_lucky <- glmer(LuckyDeckC ~ RevT_c + (1 + RevT_c | Sub), data = data, family = binomial)
summary(model_lucky)

# Fig. S1C (right): after a bad outcome (< $0.5) late in a reversal (> 10 trials), switching
# decks on the next trial ~ Q-value of the chosen deck
data$Switch_nexttrial <- 1 - dplyr::lead(data$StayResp)
data$Switch_nexttrial[dplyr::lead(data$Sub) != data$Sub] <- NA
model_switch <- glmer(Switch_nexttrial ~ Q_chosen + (1 + Q_chosen | Sub),
                      data = filter(data, RevT > 10, Outcome < 0.5), family = binomial)
summary(model_switch)

# Fig. S1A: old object value vs the Q-value of the deck it appeared in (decorrelated by design)
q_old <- ifelse(data$OldT == 1, ifelse(data$OldDeck == 1, data$Q_blue, data$Q_red), NA)
cor.test(data$ObjPP, q_old)

###################################### Encoding effects
new_columns <- c(
  "Outcome_enc", "Q_chosen_enc", "PE_enc", "PE_enc_unsigned", "PE_enc_sign",
  "PE_prevtrial_enc", "PE_prevtrial_enc_unsigned", "PE_prevtrial_enc_sign",
  "RT_enc", "RevT_enc_centered"
)
data[new_columns] <- NA
for (i in which(data$OldT == 1)) {
  row <- data[i, ]
  enc_idx <- which(data$Trial == row$encTrialNum & data$Sub == row$Sub)
  if (length(enc_idx) == 0) {
    next
  }
  enc_idx <- enc_idx[1]
  data$Q_chosen_enc[i] <- data$Q_chosen[enc_idx]
  data$PE_enc[i] <- data$PE[enc_idx]
  if (enc_idx != 1) {
    data$PE_prevtrial_enc[i] <- data$PE[enc_idx - 1]
  }
}
data$PE_enc_unsigned <- abs(data$PE_enc)
data$PE_enc_sign <- sign(data$PE_enc)
data$PE_prevtrial_enc_unsigned <- abs(data$PE_prevtrial_enc)
data$PE_prevtrial_enc_sign <- sign(data$PE_prevtrial_enc)

# Fig. S1B. Fit on complete cases so the reduced models below use exactly the same trials.
submem_data <- filter(data, !is.na(OptObj), !is.na(PE_enc), !is.na(PE_prevtrial_enc),
                      !is.na(EncRevT_c), !is.na(Q_chosen_enc))
submem_fixed <- c('PE_enc', 'PE_prevtrial_enc', 'EncRevT_c', 'Q_chosen_enc')
submem_random <- '(1 + PE_enc + PE_prevtrial_enc + Q_chosen_enc | Sub)'
fit_submem <- function(fixed) {
  glmer(as.formula(paste('OptObj ~', paste(fixed, collapse = ' + '), '+', submem_random)),
        data = submem_data, family = binomial)
}
model_submem <- fit_submem(submem_fixed)
summary(model_submem)

# likelihood-ratio tests (Fig. S1B stars): drop each fixed effect, keep the random effects
for (term in submem_fixed) {
  model_reduced <- fit_submem(setdiff(submem_fixed, term))
  cat('\nLRT for', term, '\n')
  print(anova(model_reduced, model_submem))
}



############################### NEURAL DATA ###############################

# data is pre-extracted so we have a dataframe with columns
# subject, roi, trial1, trial2, corr_z, trial_type, value_diff, trial_distance, enc_ret_match
# trial_type is either 'fb', 'choice_new', 'choice_old', or 'fb_to_choice'
all_data <- read.csv(file.path(BIDS_DIR, 'derivatives/nibetaseries_FSL/rsa_data.csv'))
df_vmpfc <- filter(all_data, roi == "vmpfc")
df_hipp <- filter(all_data, roi == "hipp")

# Membership weight matrix: equal weights for the two trials in each pair (0.5 each).
# Returns a sparse matrix with rows = observations, cols = unique trial ids.
make_Wp <- function(df) {
  weights_from_columns(df[, c("trial1", "trial2")])
}

# Fit one RSA model (subject random effects + multi-membership trial random effect)
fit_rsa <- function(df, formula, ...) {
  lmerMultiMember::lmer(formula, memberships = list(trial_members = make_Wp(df)), data = df, ...)
}

value_formula <- corr_z ~ value_diff + trial_distance + (value_diff | subject) + (1 | trial_members)
ers_formula <- corr_z ~ value_diff + enc_ret_match + trial_distance +
  (value_diff + enc_ret_match | subject) + (1 | trial_members)

results <- list()

###################################### Value RSA at feedback
results[["vmpfc"]][["fb"]] <- fit_rsa(filter(df_vmpfc, trial_type == "fb"), value_formula)
results[["hipp"]][["fb"]] <- fit_rsa(filter(df_hipp, trial_type == "fb"), value_formula)

###################################### Value RSA at old-trial (retrieval) choice
results[["vmpfc"]][["choice"]] <- fit_rsa(filter(df_vmpfc, trial_type == "choice_old"), value_formula)
results[["hipp"]][["choice"]] <- fit_rsa(filter(df_hipp, trial_type == "choice_old"), value_formula)

###################################### Encoding feedback -> retrieval choice similarity (ERS)
results[["vmpfc"]][["ers"]] <- fit_rsa(filter(df_vmpfc, trial_type == "fb_to_choice"), ers_formula)
# hipp: the full (correlated random slopes) model is kept as ers_FULLMODEL; the model
# reported/plotted uses uncorrelated random slopes (||) with more optimizer iterations.
results[["hipp"]][["ers_FULLMODEL"]] <- fit_rsa(filter(df_hipp, trial_type == "fb_to_choice"), ers_formula)
results[["hipp"]][["ers"]] <- fit_rsa(
  filter(df_hipp, trial_type == "fb_to_choice"),
  corr_z ~ value_diff + enc_ret_match + trial_distance +
    (value_diff + enc_ret_match || subject) + (1 | trial_members),
  control = lmerControl(optCtrl = list(maxfun = 1000000))
)

for (roi in c("vmpfc", "hipp")) for (analysis in c("fb", "choice", "ers")) {
  message("=== RSA model: ", roi, " / ", analysis, " ===")
  print(summary(results[[roi]][[analysis]]))
}

saveRDS(results, file.path(DATA_DIR, 'rmodels_results.rds'))

###################################### Export coefficients for python plotting
# estimate, SE, df, t, p for every coefficient; df is used for the 95% CIs in
# neural_patterns.ipynb -> nh.rsa_coefficient_plot
extract_model_results <- function(model, roi, analysis) {
  coef_summary <- coef(summary(model))
  n_coefs <- length(fixef(model))
  p_values <- numeric(n_coefs)
  dfs <- numeric(n_coefs)
  for (i in 1:n_coefs) {
    contrast <- rep(0, n_coefs)
    contrast[i] <- 1
    test_result <- contest(model, contrast, joint = FALSE)
    p_values[i] <- test_result$`Pr(>|t|)`
    dfs[i] <- test_result$df
  }
  data.frame(
    roi = roi,
    analysis = analysis,
    coefficient = rownames(coef_summary),
    estimate = coef_summary[, "Estimate"],
    se = coef_summary[, "Std. Error"],
    df = dfs,
    t_value = coef_summary[, "t value"],
    p_value = p_values
  )
}

all_results <- data.frame()
for (roi in c("vmpfc", "hipp")) {
  for (analysis in c("fb", "choice", "ers")) {
    all_results <- rbind(all_results, extract_model_results(results[[roi]][[analysis]], roi, analysis))
  }
}
write.csv(all_results, file.path(DATA_DIR, 'rmodels_results.csv'), row.names = FALSE)
print(all_results)


############### EPISODIC LIKELIHOOD & vmPFC/HIPP REACTIVATION ###############
# Does ERS (encoding feedback -> retrieval choice pattern similarity) track
# the RL model's trial-level estimate that a choice reflected retrieved
# episodic (object) value ("Ep_lik")?
#
# rsa_data.csv doesn't ship with Ep_lik, but trial1/trial2 are literal
# positional row indices into get_beh_data(sub_num)'s output (RT-not-NA
# trials, reset index) -- verified by exactly reproducing enc_ret_match from
# trial1/trial2 alone (100% agreement, subject 3, n=44253). So we can merge
# Ep_lik in directly from hybrid_data.csv without touching the pattern .pkl's.

sub_conversion <- read.csv(file.path(DATA_DIR, 'n31_subject_list.txt'))
beh_full <- read.csv(file.path(DATA_DIR, 'hybrid_data.csv'))

get_beh_data <- function(sub_num) {
  bids_sub_num <- sprintf("sub-hybrid%02d", sub_num)
  orig_sub_id <- sub_conversion$original[sub_conversion$bids == bids_sub_num][1]
  orig_sub_num <- as.integer(substr(orig_sub_id, nchar(orig_sub_id) - 1, nchar(orig_sub_id)))
  beh_full %>% filter(Sub == orig_sub_num, !is.na(RT))
}

all_data$ep_lik <- NA
for (sub_num in unique(all_data$subject)) {
  b <- get_beh_data(sub_num)
  idx <- which(all_data$subject == sub_num & all_data$trial_type == "fb_to_choice")
  # trial2 (retrieval/choice trial) is a 0-indexed python row position -> +1 for R
  all_data$ep_lik[idx] <- b$Ep_lik[all_data$trial2[idx] + 1]
}

# restrict to genuine encoding-retrieval pairs (each retrieval trial has
# exactly one true encoding match in this task, so no trial contributes to
# more than one row here -- no multi-membership term needed)
df_eplik <- all_data %>% filter(trial_type == "fb_to_choice", enc_ret_match == TRUE)

# --- trial-level mixed-effects model, per ROI ---
trial_eplik_models <- list()
for (r in unique(df_eplik$roi)) {
  df_r <- filter(df_eplik, roi == r)
  # value_diff is dropped: within enc_ret_match==TRUE pairs it is exactly 0 for
  # every row (a retrieval trial's ObjPP is by definition its encoding trial's
  # Outcome), so it carries no variance and is not a meaningful covariate here.
  trial_eplik_models[[r]] <- lmerTest::lmer(
    corr_z ~ ep_lik + trial_distance + (1 | subject),
    data = df_r
  )
  message("=== Trial-level Ep_lik model: ", r, " ===")
  print(summary(trial_eplik_models[[r]]))
}

# --- subject-level model, per ROI (plain lm -- one value per subject, no
#     repeated-measures structure left once aggregated) ---
subject_eplik_models <- list()
for (r in unique(df_eplik$roi)) {
  df_sub <- df_eplik %>%
    filter(roi == r) %>%
    group_by(subject) %>%
    summarise(mean_ers = mean(corr_z, na.rm = TRUE),
              mean_ep_lik = mean(ep_lik, na.rm = TRUE))
  subject_eplik_models[[r]] <- lm(mean_ers ~ mean_ep_lik, data = df_sub)
  message("=== Subject-level Ep_lik model: ", r, " ===")
  print(summary(subject_eplik_models[[r]]))
}



################ SUBSEQUENT MEMORY ANALYSES (RALPH) ################
# df_mem <- read.csv(file.path(DATA_DIR, 'memory_data_full.csv'))
df_mem <- read.csv(file.path(DATA_DIR, 'memory_data_for_model.csv'))
df_mem['RevT'] <- df_mem['EncRevT']

# choice memory task
model_choice <- glmer(Choice_Acc ~ abs_PE + abs_Val_mc + RevT + IsLucky + RevT*abs_Val_mc + RevT*abs_PE + (1|subject),
                               data = df_mem, family=binomial)
summary(model_choice)

# value memory task
model_value <- lmerTest::lmer(Value_Error ~ abs_PE + abs_Val_mc + RevT + IsLucky + RevT*abs_Val_mc + RevT*abs_PE + (1|subject),
                               data = df_mem)
summary(model_value)
