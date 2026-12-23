# Casual Flow — Research design and reproducibility

## Problem and contribution
The aim is to connect customer journey evidence, abandonment risk and intervention decisions, rather than equating a high abandonment score with a useful intervention. The system retains the prior logistic-regression and heuristic friction baseline and adds a distinct causal-decision research sandbox with automation. The proposed contribution is the integrated policy architecture and comparative evaluation; no first-ever, patentability or conference acceptance claim is made.

## Data provenance
- The inherited demo contains 600 synthetic shopping journeys; the old risk model uses separately seeded synthetic training (1,800) and evaluation (500) data. Existing event/feedback import is local-only.
- The new randomized simulator generates 8 friction strata including a no-detected-friction group and 16 treatment arms (one no-action control plus 5 channel/discount combinations × 3 time delays). Balanced shuffled assignments within each stratum use 80 observations/cell: 10,240 baseline observations at seed 4205. Additional batches 10–100 observations/cell are independently seeded, limited to 5. The simulator is not a dataset of observed merchant behavior.
- Each trial samples a natural purchase time from an exponential distribution. Simulated treatments add a second hazard after the scheduled delay, with explicitly specified channel/friction differences; observed purchase is the first time before 48 hours, otherwise censored. This purposely manufactures a testbed in which heterogeneity is possible. It cannot validate actual effectiveness.
- The baseline risk score is not a calibrated probability and is never interpreted as a causal treatment effect.

## RecoveryIQ
For friction stratum g and arm a, use empirical purchase probability p(g,a) = purchases / randomized assignments (intention-to-treat). Delta(g,a) = p(g,a) - p(g,control). Approximate independent-arm 95% Wald interval: delta +/- 1.96 sqrt(p_a(1-p_a)/n_a + p_0(1-p_0)/n_0). Intervals clipped to [-1,1]; descriptive and unadjusted. Small sample sizes and multiple treatment comparisons make them unsuitable for definitive inference. The highest estimated net gain is chosen; no action is an available option. Randomization only exists in the simulator; for real trials log eligibility, assignment, propensity, delivery, outcome window and non-compliance, and use independent validation.

## TimingIQ
Delay arms 0, 60 and 1440 minutes. Kaplan–Meier remaining-unconverted estimates use product of (1-d_i / n_i) across observed event times, with right-censoring at 2880 minutes. These are synthetic group intention-to-treat curves, not individualized survival predictions. Compare timing variants of each treatment. An explicit manual demo clock advance allows testing without waiting 24 hours.

## ProfitGuard
Expected incremental profit = cart value × assumed margin × estimated uplift − (contact cost + expected discount cost). The latter discount cost is charged to all estimated treated purchases, not only incremental purchasers. Worst-case reservation = ceil(contact cost + full possible discount); all pending/scheduled/executed jobs consume budget. Cancelled and blocked jobs release reservation. Budget is lifetime of the local demo campaign, not a daily allowance. The multiple-choice knapsack solver selects at most one arm per eligible journey among the top 40 high-risk, not-yet-queued candidates. Cost is rounded upward to INR 20 units, limiting DP state size and guaranteeing conservative adherence (not an exact unconstrained global optimizer). Manual queues are rechecked server-side. No actual merchant accounting is performed.

## FrictionDNA / WhatIfIQ
Extract directly-follows edge frequencies, complete sequence variants and evidence overlap from observed demo/imported events. Text uses explicit keyword matching, not trained NLP. A detected signal supports a likely explanation; process associations cannot prove causes. Counterfactual view compares randomized synthetic treatment/control probabilities with uncertainty: it does not identify what a specific customer would have done otherwise.

## LearnLoop / ExperimentIQ
New independent synthetic randomized batches are stored by seed and size in SQLite; each recalculation extends base observations and retains lineage. The evaluation random stream uses a separate seed namespace. A new simulation randomly assigns cases to no action, fixed email or adaptive estimated-profit policy in an independent simulator stream. Trial metrics include conversion rates, differences from control, approximate confidence intervals, unadjusted two-sided pooled two-proportion z-tests and per-case profit; exploratory synthetic results, not real empirical evidence. Evaluation compares per-case policy, not a shared-campaign budget allocation experiment. Exact real-world research would need ethically sourced, de-identified data and merchant consent including representative outcomes, randomized holdout, prespecified primary metric, sample-size/power analysis, multiple-comparison adjustment, drift analysis, independent test cohorts, and a real-world cost model.

## TrustGuard / automation
Consent in the demo is a synthetic boolean, not proof of real consent. Server validates role, cart status, no observed purchase, two-touch maximum, enabled channels, conservative budget and discount cap. Customer execution is always simulated, durable, and idempotent per session and step. An approved due job is processed in a SQLite transaction; no live external send occurs. Future jobs are cancelled if a purchase is recorded, including via the original case desk. Events generate local CRM ledger, support ticket / demo coupon according to channel, exported connector payload and audit. Non-sensitive friction-group recommendation coverage is shown; without protected demographic data no demographic fairness metric is established.

## Suggested prior work
- Rifat et al., FedCSIS 2022, end-to-end checkout abandonment ML and XAI: https://doi.org/10.15439/2022F167
- Rausch et al., International Journal of Market Research, 2022 issue: https://doi.org/10.1177/1470785320972526
- Esmeli & Gokce, 2025, explainable purchase behaviour: https://doi.org/10.3390/jtaer20010028
- Li et al., Journal of Marketing, 2021, retargeting timing: https://doi.org/10.1177/0022242920959043
- Triggered email marketing, 2021: https://doi.org/10.1016/j.intmar.2021.02.002
- Personalized discount targeting, ICIS 2020: https://aisel.aisnet.org/icis2020/digital_commerce/digital_commerce/7/
- Liu et al., KDD 2023, uplift for online marketing: https://doi.org/10.1145/3580305.3599820
- Shoush & Dumas, BPM Forum 2022, timing under uncertainty and resource constraints: https://doi.org/10.1007/978-3-031-16171-1_13
- Syed et al., Computers in Industry, 2020, RPA themes: https://doi.org/10.1016/j.compind.2019.103162

## Roadmap beyond prototype
1. Secure consent and data agreements; replace simulated trial records with appropriate randomized interventions.
2. Add calibrated, validated risk models and robust uplift estimation with randomized holdout; compare against random/no-action/rule baselines.
3. Validate adaptive timing with larger real survival datasets, channel eligibility and opt-outs.
4. Integrate merchant catalog margins, real coupons, verified CRM and support APIs.
5. Production workers and retry/idempotency controls, independently reviewed privacy/security, monitored external delivery and experiments; then write conference report using actual evaluation.
