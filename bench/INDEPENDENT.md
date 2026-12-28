# Independent English intent evaluation

Freeze the routing policy, training procedure, thresholds and acceptance criteria before scoring either held-out split. Create a fresh index for each corpus from its own training rows. Use only the utterance for prediction. Keep labels outside the predictor until scoring. Preserve every row, including abstentions and repeated text. Report correct, incorrect and deferred counts separately. Neither corpus has an explicit out-of-scope split.

## Reproduce the input sets

Run from the repository root. Use a private directory outside the checkout.

```sh
python3 -IB bench/independent.py --data ../blood-route-data --fetch
python3 -IB bench/independent.py --data ../blood-route-data
```

The first command downloads public data files only. The second verifies the local files offline. [independent.py](independent.py) pins the archive, English data member and 14 Snips files by SHA-256. It prints counts only. Its `datasets(directory)` iterator yields the dataset name, split, training pairs and evaluation pairs in that order. Each pair is (utterance, intent). The iterator calls both held-out sets `test`. The Snips source calls its held-out files `validate`.

| Source | Training | Held out | Distinct held-out texts | Held-out rows also in training |
|---|---:|---:|---:|---:|
| MASSIVE 1.1 en-US | 11,514 | 2,974 | 2,970 | 21 |
| Snips full | 13,784 | 700 | 697 | 2 |

The two held-out sets share zero byte-identical utterances. The original public [CLINC150 and BANKING77 files](PROTOCOL.md) contain exact matches for 40 MASSIVE held-out rows, all in CLINC150, and zero Snips held-out rows. Taking the union with each corpus's own training rows flags 59 MASSIVE and two Snips held-out rows. A separate sensitivity check excluding those rows would retain 2,915 and 698. The main evaluation keeps all rows. Exact comparisons cannot detect every paraphrase.

## Data and attribution

**MASSIVE** uses the [Amazon Science release](https://github.com/alexa/massive/tree/f966f21846043aabef9b0f974fa7970027f43738) and its [1.1 archive](https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz). The English file `1.1/data/en-US.jsonl` has 60 intents. Retain `utt` and `intent` in source order for `train` and `test`. Exclude all 2,033 development rows. The archive's LICENSE and NOTICE credit Amazon.com Inc. or its affiliates and the English source SLURP, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). SLURP shares provenance, so it cannot serve as an independent replication of this English test.

- FitzGerald et al. (2022), [MASSIVE, a multilingual natural language understanding dataset](https://arxiv.org/abs/2204.08582).
- Bastianelli et al. (2020), [SLURP, a spoken language understanding resource package](https://aclanthology.org/2020.emnlp-main.588/).

**Snips** uses the [2017 custom-intent release](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines) maintained by Sonos under [CC0 1.0](https://github.com/sonos/nlu-benchmark/blob/b86ac7f1577868c42158d0dec77db50956046696/LICENSE). Combine seven full training files and separately combine seven validation files. Concatenate the text segments without inserting spaces. Read the PlayMusic training file as Latin-1 and the others as UTF-8. Mix validation rows by ascending SHA-256 of utterance bytes to avoid revealing the original per-intent grouping through position. This adapts the original slot-filling benchmark to selective intent classification.

- Coucke A. et al. (2018), [Snips Voice Platform: an embedded Spoken Language Understanding system for private-by-design voice interfaces](https://arxiv.org/abs/1805.10190). Privacy in Machine Learning and Artificial Intelligence workshop, ICML 2018.

Training labels simulate reviewed data. The benchmark measures recommendations under that assumption. It does not establish that any suggestion can safely authorize a real action.
