# Consensus policy 1

Fixed before evaluating MASSIVE and Snips. The previous CLINC and BANKING77 error counts informed this project. Treat those tests as regression tests. Keep all rows, report correct, wrong, deferred and coverage. A single wrong local label fails the zero-error target on that corpus. Count deferrals separately. A policy routing no requests cannot pass. No training or corrections from test labels.

Each corpus has its own index. Fold ASCII case and split on non-ASCII-alphanumeric characters. Ignore empty training examples and texts longer than 64 tokens. Deduplicate raw training pairs. Require two distinct query words seen together in at least 10 training texts, all agreeing on a single in-scope label. Veto any other unanimous pair with at least two votes for another label. Each word must have at least two training texts supporting the candidate. At least one word must have at least five votes for that label and at least 80% agreement.

Compare each query with the references twice, first on unique words then on unique words and ordered adjacent pairs at half weight. Use weighted Sørensen–Dice similarity with integer weights round(1,000,000 × ln((N+1)/(document frequency+1))^1.5). In each comparison the fifth best candidate-label match must beat the best competing label by at least 0.10. The host supplies these two margins in integer millionths to the Blood process. The independent scorer recomputes the thresholds by counting qualifying rows. The two implementations must agree on every suggested label or abstention.

The thresholds were chosen using CLINC validation and the same BANKING77 training partition as v2. The policy is an advisory classifier, never an action authorization.
