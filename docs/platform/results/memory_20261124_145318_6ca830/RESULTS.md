# Memory retrieval benchmark results

Controlled passage-to-paper retrieval on existing group papers. No Gemini/API calls.
Word deletion is a deterministic lexical perturbation, not human-validated paraphrasing.
Source-absent acceptance is a diagnostic proxy, not a human-labeled semantic false-positive rate.
One query has one provenance source; other genuinely relevant papers may be unlabeled.
Latency includes query embedding/search/reranking as applicable; excludes model loading, corpus embedding, PDF parsing and generation.

| Method / split / variant | N+ | N absent | Hit@1 | Hit@5 | MRR@10 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| bm25/validation/verbatim | 32 | 8 | 1.0000 | 1.0000 | 1.0000 | 26.0 | 29.5 |
| bm25/validation/word_deletion | 32 | 8 | 1.0000 | 1.0000 | 1.0000 | 22.3 | 27.0 |
| bm25/test/verbatim | 96 | 24 | 1.0000 | 1.0000 | 1.0000 | 25.6 | 30.5 |
| bm25/test/word_deletion | 96 | 24 | 1.0000 | 1.0000 | 1.0000 | 22.5 | 27.1 |
| dense/validation/verbatim | 32 | 8 | 1.0000 | 1.0000 | 1.0000 | 64.3 | 73.8 |
| dense/validation/word_deletion | 32 | 8 | 1.0000 | 1.0000 | 1.0000 | 51.6 | 61.2 |
| dense/test/verbatim | 96 | 24 | 1.0000 | 1.0000 | 1.0000 | 64.9 | 75.2 |
| dense/test/word_deletion | 96 | 24 | 1.0000 | 1.0000 | 1.0000 | 51.9 | 60.4 |
| dense_reranker/validation/verbatim | 32 | 8 | 0.9688 | 1.0000 | 0.9844 | 2950.4 | 3926.4 |
| dense_reranker/validation/word_deletion | 32 | 8 | 1.0000 | 1.0000 | 1.0000 | 2825.9 | 3656.6 |
| dense_reranker/test/verbatim | 96 | 24 | 1.0000 | 1.0000 | 1.0000 | 3077.4 | 4009.4 |
| dense_reranker/test/word_deletion | 96 | 24 | 0.9792 | 1.0000 | 0.9878 | 2847.9 | 3594.0 |

## Acceptance at semantic threshold 0.5

- dense_reranker/validation/verbatim: correct source accepted = 1.0000; source-absent acceptance = 1.0000.
- dense_reranker/validation/word_deletion: correct source accepted = 1.0000; source-absent acceptance = 1.0000.
- dense_reranker/test/verbatim: correct source accepted = 1.0000; source-absent acceptance = 1.0000.
- dense_reranker/test/word_deletion: correct source accepted = 1.0000; source-absent acceptance = 0.9583.
