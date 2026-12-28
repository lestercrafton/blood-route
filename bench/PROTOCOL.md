# Selective intent routing protocol

We test how often a local rule can suggest the right intent and how often it would misroute a request. Each benchmark row is one incoming utterance. There is no model call, generated answer, approval or financial transaction. A fallback is **unscored**. Coverage estimates potential opportunities for local handling only if a host would otherwise have asked a model on every row.

## Data and boundaries

- **CLINC150 full** from [Larson et al. (2019)](https://aclanthology.org/D19-1131/). The [pinned data](https://github.com/clinc/oos-eval/blob/828f8093932c8fe6ca7936c3d2e52903b1c523de/data/data_full.json) use the original [CC BY 3.0 license](https://github.com/clinc/oos-eval/blob/828f8093932c8fe6ca7936c3d2e52903b1c523de/LICENSE). Combine each split with its matching out-of-scope (OOS) split, in that order. Train on 15,100 rows. Validate on 3,100 rows including 100 OOS. Test on 5,500 rows including 1,000 OOS. Do not train on validation.
- **BANKING77** from [Casanueva et al. (2020)](https://aclanthology.org/2020.nlp4convai-1.5/). PolyAI's [pinned data](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data) use [CC BY 4.0](https://github.com/PolyAI-LDN/task-specific-datasets/blob/57ec275d8078af65b7731c2a98be812d844a6d6b/LICENSE). For a development diagnostic, hold every fifth training row out, starting at zero after removing the header (2,001 of 10,003). For the official test, use all 10,003 training rows. BANKING77 has no OOS set.
- No raw utterances are distributed. [run.py](run.py) pins SHA-256 digests. The optional download only retrieves public dataset files. Development transforms input into candidate keys in memory. Freeze the rule and threshold before scoring the official tests.

## Candidate policies

**v1 exact.** Keep byte-identical UTF-8 text. Assign the sole in-scope label from training. Ambiguous examples go to review. A miss goes to the model queue.

**v2 phrase.** Split on every character outside ASCII letters and digits. Lowercase ASCII letters. Count a contiguous sequence of four tokens at most once per distinct training text and label. A sequence becomes a rule only if at least 15 distinct texts contain it and all are labeled with the same in-scope intent. OOS training examples veto rules they contradict and can never nominate a label. If multiple applicable rules nominate different intents, send to review. If none apply, defer. No fallback to exact or folded matching.

On CLINC validation we explored direct, normalized and politeness-stripped matches, as well as several token lengths and support thresholds. Trigrams with support 15 gave 468 correct and 4 wrong suggestions. Four-token rules at the same support gave 207 correct and zero wrong, so we selected the latter for evaluation. BANKING77 development data served as a separate check. Validation results have selection bias.

## Execution and scoring

The host builds a separate index for each dataset and mode. For each utterance, the Blood CLI supplies a key. The host finds candidates and reports conflict status. Blood rechecks the match and returns a queue. Each query uses current scope, reviewed training labels, no mandatory review, no missing facts and zero stalls. This is a benchmark assumption. Production callers must check each of those conditions. Empty normalized keys abstain.

The scorer compares every predicted local label or abstention to a second implementation with its own feature extraction, voting and matching code. It also checks key values and route selection. A SHA-256 digest covers the ordered JSON arrays of route and label, one per row with a final newline. This verifies repeatability against recorded output. Gold labels independently determine correctness. Agreement between implementations cannot establish correctness of an intent.

- Coverage = local nominations / all utterances.
- Local precision = correct local nominations / local nominations. It is undefined if there are no nominations.
- Every local nomination on an OOS query is wrong and appears in both error counts.
- Every deferred row remains in the coverage denominator. We do not combine unknown downstream results with local precision.
- The initial CLI supports exact only. The v2 re-run of exact must reproduce the baseline validation hashes. Test v1 and v2 on the same fixed rows.

A single test error refutes guaranteed correctness. Even zero validation errors cannot justify automatic consequential actions. Language, negation, mixed intents and changes in the label set can invalidate a previously consistent association. Require fresh evidence and an independent authorization decision. Evaluate new policies on new held-out data.
