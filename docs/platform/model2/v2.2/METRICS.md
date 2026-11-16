# PaperGuard Model 2 (LUKE-large) – test metrics

Labels of the `test` split are the auto-labeling pipeline (DIC + rules + GLiNER + Qwen), i.e. these numbers measure agreement with that teacher, not human accuracy. `gold_test` (if present) is human-reviewed. Thresholds were chosen on `val` only; test was evaluated once.

## test (72 papers, ~9.72 s/paper end-to-end on one T4)

| Metric | P | R | F1 | 95% CI (F1, bootstrap by paper) |
|---|---|---|---|---|
| NER strict (span+type) | 0.8243 | 0.8865 | 0.8543 | [0.8335, 0.8706] |
| NER word overlap | 0.8329 | 0.8804 | 0.856 | [0.8355, 0.8731] |
| RE, reference entities | 0.6305 | 0.6089 | 0.6195 | [0.566, 0.6677] |
| RE end-to-end | 0.3532 | 0.4518 | 0.3965 | [0.3433, 0.4532] |
| FACT slots, reference entities | 0.6875 | 0.5878 | 0.6338 | [0.5683, 0.6895] |
| FACT exact, reference entities | 0.2569 | 0.2998 | 0.2767 | [0.1597, 0.3978] |
| FACT exact end-to-end | 0.1 | 0.2038 | 0.1342 | [0.0618, 0.2136] |
| FACT exact end-to-end, accepted only | 0.0955 | 0.0153 | 0.0263 | [0.0062, 0.0516] |

Per type (NER strict F1): MODEL=0.6653, DATASET=0.7532, METRIC=0.796, VALUE=0.9158, SPLIT=0.9276, CITATION=0.9962

Per relation (RE reference entities F1): MODEL_VALUE=0.763, DATASET_VALUE=0.4974, METRIC_VALUE=0.6619, SPLIT_VALUE=0.2457

Value role: {'accuracy': 0.9037, 'macro_f1': 0.5614, 'n': 8723}
