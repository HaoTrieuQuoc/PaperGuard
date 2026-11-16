# PaperGuard Model 2 (LUKE-large) – report

Evaluation split: **test** (72 papers, ~9.72 s/paper end-to-end). Reference = auto-labeling pipeline unless split is `gold_test`.

| Task | Setting | Precision | Recall | F1 | 95% CI (F1) | TP | FP | FN | F1 ≥ 0.80 |
|---|---|---|---|---|---|---|---|---|---|
| NER | strict span + type | 0.8243 | 0.8865 | 0.8543 | [0.834, 0.871] | 19418 | 4139 | 2486 | ✓ |
| NER | word overlap | 0.8329 | 0.8804 | 0.856 | [0.836, 0.873] | 22042 | 4423 | 2995 | ✓ |
| RE | reference entities | 0.6305 | 0.6089 | 0.6195 | [0.566, 0.668] | 8433 | 4942 | 5417 | ✗ |
| RE | end-to-end | 0.3532 | 0.4518 | 0.3965 | [0.343, 0.453] | 6258 | 11458 | 7592 | ✗ |
| FACT slots | reference entities | 0.6875 | 0.5878 | 0.6338 | [0.568, 0.690] | 8177 | 3717 | 5734 | ✗ |
| FACT exact | reference entities | 0.2569 | 0.2998 | 0.2767 | [0.160, 0.398] | 334 | 966 | 780 | ✗ |
| FACT exact | end-to-end | 0.1 | 0.2038 | 0.1342 | [0.062, 0.214] | 227 | 2043 | 887 | ✗ |
| FACT exact | end-to-end, accepted only | 0.0955 | 0.0153 | 0.0263 | [0.006, 0.052] | 17 | 161 | 1097 | ✗ |
| Value role | reference entities |  |  | 0.5614 | accuracy 0.9037 | <NA> | <NA> | <NA> | ✗ |

## NER per type

| Type | Precision | Recall | F1 | 95% CI (F1) | Support (reference) | Predicted |
|---|---|---|---|---|---|---|
| MODEL | 0.602 | 0.7435 | 0.6653 | [0.612, 0.707] | 4506 | 5565 |
| DATASET | 0.741 | 0.7658 | 0.7532 | [0.661, 0.817] | 1793 | 1853 |
| METRIC | 0.8222 | 0.7713 | 0.796 | [0.754, 0.830] | 1937 | 1817 |
| VALUE | 0.8838 | 0.9501 | 0.9158 | [0.878, 0.944] | 8723 | 9378 |
| SPLIT | 0.9558 | 0.901 | 0.9276 | [0.888, 0.955] | 192 | 181 |
| CITATION | 0.9952 | 0.9973 | 0.9962 | [0.994, 0.998] | 4753 | 4763 |

## RE per relation (reference entities)

| Type | Precision | Recall | F1 | 95% CI (F1) | Support (reference) | Predicted |
|---|---|---|---|---|---|---|
| MODEL_VALUE | 0.8506 | 0.6917 | 0.763 | [0.694, 0.829] | 3737 | 3039 |
| DATASET_VALUE | 0.4474 | 0.5598 | 0.4974 | [0.409, 0.582] | 4371 | 5469 |
| METRIC_VALUE | 0.7243 | 0.6094 | 0.6619 | [0.581, 0.735] | 5474 | 4606 |
| SPLIT_VALUE | 0.249 | 0.2425 | 0.2457 | [0.030, 0.553] | 268 | 261 |

## FACT slots (reference entities)

| Type | Precision | Recall | F1 | 95% CI (F1) | Support (reference) | Predicted |
|---|---|---|---|---|---|---|
| MODEL | 0.8829 | 0.7145 | 0.7898 | [0.716, 0.859] | 3513 | 2843 |
| DATASET | 0.5673 | 0.5377 | 0.5521 | [0.454, 0.636] | 4337 | 4111 |
| METRIC | 0.6926 | 0.5668 | 0.6234 | [0.523, 0.707] | 5803 | 4749 |
| SPLIT | 0.2408 | 0.1783 | 0.2049 | [0.021, 0.556] | 258 | 191 |

## Data

| Split | Papers | MODEL | DATASET | METRIC | VALUE | SPLIT | CITATION | RE true | FACT complete |
|---|---|---|---|---|---|---|---|---|---|
| train | 649 | 49721 | 13738 | 15544 | 101656 | 1693 | 40942 | 170845 | 32816 |
| val | 79 | 5965 | 1598 | 2228 | 13240 | 307 | 5141 | 22423 | 4898 |
| test | 72 | 4506 | 1793 | 1937 | 8723 | 192 | 4753 | 13850 | 2627 |

## Thresholds (chosen on validation)

| Model | Threshold | Value |
|---|---|---|
| ner | MODEL | 0.35 |
| ner | DATASET | 0.25 |
| ner | METRIC | 0.55 |
| ner | VALUE | 0.25 |
| ner | SPLIT | 0.85 |
| ner | CITATION | 0.3 |
| re | re:MODEL | 0.5 |
| re | re:DATASET | 0.15 |
| re | re:METRIC | 0.5 |
| re | re:SPLIT | 0.6 |
| re | fact:MODEL | 0.65 |
| re | fact:DATASET | 0.4 |
| re | fact:METRIC | 0.5 |
| re | fact:SPLIT | 0.75 |
| re | complete_min_conf | 0.95 |
| re | role_review | 0.6 |

## Demo – 978-3-031-70344-7_9

| page | value | model | dataset | metric | split | role | status | review | min slot conf | = reference | section |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12 | 87.0 | FedFA | CIFAR-10 | test accuracy | unspecified | absolute_result | complete | yes | 0.729 | ✗ | Experimental Setup |
| 12 | 90.7 | Pre-ResNet | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.493 | ✗ | Experimental Setup |
| 12 | 51.9 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.427 | ✗ | Experimental Setup |
| 12 | 75.8 | Flexi Fed | CIFAR-10 | test accuracy | unspecified | absolute_result | complete | yes | 0.484 | ✗ | Experimental Setup |
| 12 | 79.7 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.403 | ✗ | Experimental Setup |
| 12 | 48.7 | FedFA | CIFAR-10 | Accuracy | unspecified | absolute_result | complete | yes | 0.588 | ✗ | Experimental Setup |
| 12 | 47.0 | Flexi Fed | CIFAR-10 | Accuracy | unspecified | absolute_result | complete | yes | 0.557 | ✗ | Experimental Setup |
| 12 | 51.7 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.724 | ✗ | Experimental Setup |
| 12 | 50.7 | FL | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.673 | ✗ | Experimental Setup |
| 12 | 49.8 | NeFL | CIFAR-10 | test accuracy | unspecified | absolute_result | complete | yes | 0.689 | ✗ | Experimental Setup |
| 12 | 73.3 | FedFA | CIFAR-10 | test accuracies | unspecified | absolute_result | complete | yes | 0.717 | ✗ | Experimental Setup |
| 12 | 39.9 | Flexi Fed | CIFAR-10 | Accuracy | unspecified | absolute_result | complete | yes | 0.505 | ✗ | Experimental Setup |
| 12 | 46.6 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.69 | ✗ | Experimental Setup |
| 12 | 40.7 | FL | CIFAR-10 | test accuracy | unspecified | absolute_result | complete | yes | 0.589 | ✗ | Experimental Setup |
| 12 | 42.8 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.751 | ✗ | Experimental Setup |
| 12 | 39.5 | NeFL | CIFAR-10 | test accuracy | unspecified | absolute_result | complete | yes | 0.615 | ✗ | Experimental Setup |
| 12 | 33.4 | FedFA | CIFAR-10 | test accuracies | unspecified | absolute_result | complete | yes | 0.644 | ✗ | Experimental Setup |
| 12 | 82.7 | FedFA | CIFAR-10 | test accuracy | unspecified | absolute_result | complete | yes | 0.69 | ✓ | Experimental Setup |
| 12 | 81.5 | FedFA | Fashion-MNIST | test accuracy | unspecified | absolute_result | complete | yes | 0.409 | ✗ | Experimental Setup |
| 12 | 21.1 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.457 | ✗ | Experimental Setup |
| 12 | 24.3 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.572 | ✗ | Experimental Setup |
| 12 | 31.9 | FedFA | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.423 | ✗ | Experimental Setup |
| 12 | 32.1 | FL | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.434 | ✗ | Experimental Setup |
| 12 | 56.1 | NeFL | CIFAR-100 | Accuracy | unspecified | absolute_result | complete | yes | 0.432 | ✗ | Experimental Setup |
| 14 | 2.29 | MACE | CIFAR-10 | Test Accuracy | unspecified | absolute_result | complete | yes | 0.518 | ✗ | Experimental Setup |

![summary_f1](figures/summary_f1.png)

![per_type_f1](figures/per_type_f1.png)

![role_confusion](figures/role_confusion.png)

![per_paper_f1](figures/per_paper_f1.png)

![training_curves](figures/training_curves.png)

![complete_curve](figures/complete_curve.png)

![label_distribution](figures/label_distribution.png)

![demo_page](figures/demo_page.png)
