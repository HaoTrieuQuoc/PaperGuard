"""Recompute Tables 6.5 and 6.6 (Paper Memory passage benchmark) from a run's predictions.jsonl.

Usage:
    python recompute_memory_tables.py <run_dir> [--thresholds 0.5,0.7,0.75]

No model is loaded: every number comes from the stored rankings and verifier scores.
95% CIs: 1,000 bootstrap resamples of source papers, seed 42.
"""
import argparse, collections, json, random
from pathlib import Path


def load(run_dir):
    path = Path(run_dir) / 'predictions.jsonl'
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def hit1(rows):
    pos = [r for r in rows if r['relevant_paper_ids']]
    return sum(r['ranking'][:1] == r['relevant_paper_ids'][:1] for r in pos) / len(pos) if pos else None


def mrr10(rows):
    pos = [r for r in rows if r['relevant_paper_ids']]
    return sum(next((1 / (i + 1) for i, p in enumerate(r['ranking'][:10]) if p in r['relevant_paper_ids']), 0)
               for r in pos) / len(pos) if pos else None


def correct_at(rows, t):
    pos = [r for r in rows if r['relevant_paper_ids']]
    return sum(r['scores'].get(r['relevant_paper_ids'][0], 0) >= t for r in pos) / len(pos) if pos else None


def absent_at(rows, t):
    neg = [r for r in rows if not r['relevant_paper_ids']]
    return sum(any(s >= t for s in r['scores'].values()) for r in neg) / len(neg) if neg else None


LEX_GATE = 0.40


def app_correct_at(rows, t):
    pos = [r for r in rows if r['relevant_paper_ids']]
    return sum(any(sm > t or lx > LEX_GATE for sm, lx in r.get('pairs', {}).get(r['relevant_paper_ids'][0], []))
               for r in pos) / len(pos) if pos else None


def app_absent_at(rows, t):
    neg = [r for r in rows if not r['relevant_paper_ids']]
    return sum(any(sm > t or lx > LEX_GATE for prs in r.get('pairs', {}).values() for sm, lx in prs)
               for r in neg) / len(neg) if neg else None


def paper_ci(rows, fn, resamples=1000):
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r['source_paper_id']].append(r)
    keys = sorted(groups)
    rng = random.Random(42)
    vals = []
    for _ in range(resamples):
        sample = [r for k in (rng.choice(keys) for _ in keys) for r in groups[k]]
        v = fn(sample)
        if v is not None:
            vals.append(v)
    if not vals:
        return ''
    vals.sort()
    return f' [{vals[int(.025 * len(vals))]:.3f}-{vals[min(len(vals) - 1, int(.975 * len(vals)))]:.3f}]'


def fmt(v):
    return 'n/a' if v is None else f'{v:.3f}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run_dir')
    ap.add_argument('--split', default='test')
    ap.add_argument('--thresholds', default='0.5,0.7,0.75')
    args = ap.parse_args()
    thresholds = [float(x) for x in args.thresholds.split(',')]
    rows = [r for r in load(args.run_dir) if r['split'] == args.split]
    variants = sorted({r['variant'] for r in rows})
    methods = ['bm25', 'dense', 'dense_reranker']

    print(f'# Table 6.5: Hit@1 and MRR@10 ({args.split})\n')
    print('| Variant | ' + ' | '.join(f'{m} Hit@1 | {m} MRR@10' for m in methods) + ' |')
    print('|---' * (1 + 2 * len(methods)) + '|')
    for v in variants + ['ALL']:
        cells = []
        for m in methods:
            sub = [r for r in rows if r['method'] == m and (v == 'ALL' or r['variant'] == v)]
            cells += [fmt(hit1(sub)) + paper_ci(sub, hit1), fmt(mrr10(sub)) + paper_ci(sub, mrr10)]
        print(f'| {v} | ' + ' | '.join(cells) + ' |')

    rer = [r for r in rows if r['method'] == 'dense_reranker']
    print(f'\n# Table 6.6: verifier acceptance ({args.split})\n')
    print('| Variant | ' + ' | '.join(f'correct@{t} | absent@{t}' for t in thresholds) + ' |')
    print('|---' * (1 + 2 * len(thresholds)) + '|')
    for v in variants + ['ALL']:
        sub = [r for r in rer if v == 'ALL' or r['variant'] == v]
        cells = []
        for t in thresholds:
            cells += [fmt(correct_at(sub, t)) + paper_ci(sub, lambda s, t=t: correct_at(s, t)),
                      fmt(absent_at(sub, t)) + paper_ci(sub, lambda s, t=t: absent_at(s, t))]
        print(f'| {v} | ' + ' | '.join(cells) + ' |')

    if rer and 'pairs' in rer[0]:
        print(f'\n# Table 6.6b: acceptance as deployed (STS > t OR lexical > {LEX_GATE})\n')
        print('| Variant | ' + ' | '.join(f'correct@{t} | absent@{t}' for t in thresholds) + ' |')
        print('|---' * (1 + 2 * len(thresholds)) + '|')
        for v in variants + ['ALL']:
            sub = [r for r in rer if v == 'ALL' or r['variant'] == v]
            cells = []
            for t in thresholds:
                cells += [fmt(app_correct_at(sub, t)) + paper_ci(sub, lambda s, t=t: app_correct_at(s, t)),
                          fmt(app_absent_at(sub, t)) + paper_ci(sub, lambda s, t=t: app_absent_at(s, t))]
            print(f'| {v} | ' + ' | '.join(cells) + ' |')


if __name__ == '__main__':
    main()
