import collections
import csv
import hashlib
import json
import math
from pathlib import Path

root=Path(r'D:\PaperGuard_Final\platform\backend\data\benchmark_runs\memory\20261124_145318_6ca830')
out=Path(__file__).parent
load=lambda name:json.loads((root/name).read_text(encoding='utf-8-sig'))
jl=lambda name:[json.loads(s) for s in (root/name).read_text(encoding='utf-8').splitlines()]
meta=load('execution_20261124_145318.json');reported=load('metrics.json')
queries=jl('queries.jsonl');rows=jl('predictions.jsonl');manifest=jl('manifest.jsonl');corpus=jl('corpus.jsonl')
assert len(queries)==320 and len(rows)==960 and len(manifest)==80 and len(corpus)==4250
assert len({(r['query_id'],r['method']) for r in rows})==960
lookup={q['query_id']:q for q in queries};assert len(lookup)==320
paper_splits=collections.defaultdict(set)
for q in queries:paper_splits[q['source_paper_id']].add(q['split'])
assert all(len(s)==1 for s in paper_splits.values())
indexed={c['paper_id'] for c in corpus};assert len(indexed)==64
for q in queries:
    assert bool(q['relevant_paper_ids'])==(q['source_paper_id'] in indexed)
for row in rows:
    assert row['relevant_paper_ids']==lookup[row['query_id']]['relevant_paper_ids']
    assert row['split']==lookup[row['query_id']]['split']
    assert math.isfinite(row['elapsed_ms']) and row['elapsed_ms']>=0
    assert len(row['ranking'])==len(set(row['ranking'])) and set(row['ranking'])<=indexed
    if row['method']=='dense_reranker':
        assert set(row['accepted'])=={p for p,s in row['scores'].items() if s>=.5}
        assert all(math.isfinite(s) and 0<=s<=1 for s in row['scores'].values())
for name,h in meta['dataset_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest().upper()==h
script=Path(r'D:\PaperGuard_Final\platform\backend\scripts\benchmark_memory_retrieval_real.py')
assert hashlib.sha256(script.read_bytes()).hexdigest().upper()==meta['script_sha256']
checks=0
for key,expected in reported['results'].items():
    method,split,variant=key.split('/')
    group=[r for r in rows if (r['method'],r['split'],r['variant'])==(method,split,variant)]
    pos=[r for r in group if r['relevant_paper_ids']];neg=[r for r in group if not r['relevant_paper_ids']]
    values={'queries':len(group),'positive_queries':len(pos),'source_absent_queries':len(neg)}
    for k in [1,5,10]:values[f'hit_at_{k}']=sum(bool(set(r['ranking'][:k]) & set(r['relevant_paper_ids'])) for r in pos)/len(pos)
    values['mrr_at_10']=sum(next((1/(i+1) for i,p in enumerate(r['ranking'][:10]) if p in r['relevant_paper_ids']),0) for r in pos)/len(pos)
    times=sorted(r['elapsed_ms'] for r in group)
    values['latency_p50_ms']=times[len(times)//2];values['latency_p95_ms']=times[min(len(times)-1,int(len(times)*.95))]
    if method=='dense_reranker':
        values['accepted_correct_source_rate']=sum(bool(set(r['accepted']) & set(r['relevant_paper_ids'])) for r in pos)/len(pos)
        values['source_absent_acceptance_rate']=sum(bool(r['accepted']) for r in neg)/len(neg)
    for name,v in values.items():assert math.isclose(v,expected[name],abs_tol=1e-10),(key,name,v,expected[name]);checks+=1
raw=(root/'console_20261124_145318.log').read_bytes()
begin=raw.index(b'\x00')-1;end=raw.rindex(b'Finished UTC:')
text=raw[:begin].decode('utf-8-sig')+raw[begin:end].decode('utf-16le')+raw[end:].decode('utf-8')
assert 'QUERY 320/320' in text and 'COMPLETE ' in text
assert sum(line.startswith('QUERY ') for line in text.splitlines())==320
(out/'console_20261124_145318.readable.log').write_text(text,encoding='utf-8')
result={'run':root.name,'verified':True,'query_count':len(queries),'predictions':len(rows),
        'metric_fields_recomputed':checks,'dataset_and_script_hashes_match':True,'no_cross_split_source_papers':True,
        'log_contains_320_queries_and_complete':True,'original_log_sha256':hashlib.sha256(raw).hexdigest(),
        'evidence_limitations':['Original console mixes UTF-8 and UTF-16LE; readable log is derived, original preserved.',
          'execution JSON versions is empty. metrics.json contains Python and torch; other historical runtime versions are not captured.',
          'Pretrained retrieval evaluation, not training; no human-validated paraphrase queries.']}
(out/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
