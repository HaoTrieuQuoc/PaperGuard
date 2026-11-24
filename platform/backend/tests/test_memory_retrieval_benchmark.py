import importlib.util
from pathlib import Path
import pytest
import json
import sys

spec = importlib.util.spec_from_file_location('real_benchmark', Path(__file__).parents[1]/'scripts'/'benchmark_memory_retrieval_real.py')
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)

def test_ranking_metrics_use_positive_queries_and_keep_absent_source_diagnostic_separate():
    rows=[{'method':'dense_reranker','relevant_paper_ids':['p'], 'ranking':['x','p'], 'accepted':['p'],'elapsed_ms':2},
          {'method':'dense_reranker','relevant_paper_ids':['q'], 'ranking':['x'], 'accepted':[],'elapsed_ms':4},
          {'method':'dense_reranker','relevant_paper_ids':[], 'ranking':['x'], 'accepted':['x'],'elapsed_ms':3}]
    result=bench.metrics(rows)
    assert result['hit_at_1']==0
    assert result['hit_at_5']==.5
    assert result['mrr_at_10']==.25
    assert result['accepted_correct_source_rate']==.5
    assert result['source_absent_acceptance_rate']==1

def test_document_ranking_deduplicates_multiple_chunks_from_one_paper():
    chunks=[{'paper_id':'a'},{'paper_id':'a'},{'paper_id':'b'}]
    assert bench.unique_papers([1,0,2],chunks)==['a','b']

def test_empty_query_groups_have_no_fabricated_scores():
    assert bench.metrics([])['mrr_at_10'] is None

def test_resume_reuses_completed_queries_and_rejects_changed_settings(tmp_path, monkeypatch):
    import numpy as np
    from paperguard.memory import embedder, reranker
    class Embedder:
        model_name='fixture-embedding'
        def encode(self,texts,**kwargs):return np.array([[1.,0.] for _ in texts],dtype=np.float32)
    class Verifier:
        model_name='fixture-verifier'
        calls=0
        def predict(self,pairs,**kwargs):
            self.calls+=1
            return [.9 for _ in pairs]
    verifier=Verifier()
    monkeypatch.setattr(embedder,'get_embedder',lambda:Embedder())
    monkeypatch.setattr(reranker,'get_verifier',lambda:verifier)
    bench.jsonl(tmp_path/'corpus.jsonl',[{'paper_id':'p','chunk_id':'p:0','text':'Source passage'}])
    bench.jsonl(tmp_path/'queries.jsonl',[
        {'query_id':'q1','text':'Positive query','variant':'verbatim','split':'test','source_paper_id':'p','relevant_paper_ids':['p']},
        {'query_id':'q2','text':'Source absent query','variant':'verbatim','split':'validation','source_paper_id':'absent','relevant_paper_ids':[]}])
    bench.write_json(tmp_path/'dataset_config.json',{'embedding':'fixture-embedding','verifier':'fixture-verifier'})
    argv=['benchmark','--output',str(tmp_path)]
    monkeypatch.setattr(sys,'argv',argv)
    bench.main()
    assert verifier.calls==2
    # An interrupted second query: only its first method is durable.
    rows=bench.load_jsonl(tmp_path/'predictions.jsonl')
    bench.jsonl(tmp_path/'predictions.jsonl',rows[:4])
    with (tmp_path/'predictions.jsonl').open('a') as f:f.write('{partial')
    monkeypatch.setattr(sys,'argv',argv+['--resume'])
    bench.main()
    assert verifier.calls==3
    assert len(bench.load_jsonl(tmp_path/'predictions.jsonl'))==6
    assert (tmp_path/'review_cases.csv').exists()
    monkeypatch.setattr(sys,'argv',argv+['--resume','--threshold','.8'])
    with pytest.raises(ValueError,match='Cannot resume'):bench.main()
