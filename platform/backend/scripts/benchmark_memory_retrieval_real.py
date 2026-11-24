"""Reproducible local passage-to-paper retrieval benchmark. No LLM or API calls."""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

def jsonl(path, rows):
    path.write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in rows), encoding='utf-8')

def load_jsonl(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]

def tokens(text):
    return re.findall(r'[a-z0-9]+', text.lower())

def number(value, digits=4):
    return 'N/A' if value is None else f'{value:.{digits}f}'

def unique_papers(indices, chunks):
    result=[]
    for idx in indices:
        pid=chunks[int(idx)]['paper_id']
        if pid not in result:
            result.append(pid)
    return result

def prepare(args, emb, verifier):
    from paperguard.memory.chunker import chunk_paper_ir, CHUNK_VERSION
    rows=json.loads(args.inventory.read_text(encoding='utf-8'))['normalized_candidates']
    rows=sorted(rows,key=lambda r:r['paper_id'])
    if len({r['paper_id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate source paper IDs')
    rng=random.Random(42);ids=[r['paper_id'] for r in rows];rng.shuffle(ids)
    absent=set(ids[:16]);val=set(ids[16:32]) | set(ids[:4])
    corpus=[];queries=[];manifest=[];seen=set()
    for row in rows:
        pdf=Path(row['pdf']);sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
        if sha != row['sha256'] or sha in seen:
            raise ValueError('Changed or duplicate PDF: '+str(pdf))
        seen.add(sha)
        result_path=pdf.parent/'result.json'
        paper=json.loads(result_path.read_text(encoding='utf-8'))['paper']
        chunks=chunk_paper_ir(paper, tokenizer=(emb.tokenizer,verifier.tokenizer))
        pid=row['paper_id'];split='validation' if pid in val else 'test'
        manifest.append({**row,'pdf_sha256':sha,'paper_ir_sha256':hashlib.sha256(result_path.read_bytes()).hexdigest(),
                         'role':'held_out_source' if pid in absent else 'indexed_source','split':split,'chunks':len(chunks)})
        if pid not in absent:
            corpus.extend({**c,'paper_id':pid,'chunk_id':f'{pid}:{c["chunk_idx"]}'} for c in chunks)
        # Two separated passages, chosen by position without consulting model scores.
        eligible=[c for c in chunks if c['n_words']>=60 and len(tokens(c['text']))>=60]
        if len(eligible)<2:
            raise ValueError('Insufficient query passages: '+pid)
        for j,c in enumerate([eligible[0],eligible[len(eligible)//2]]):
            words=c['text'].split();base=' '.join(words[:80])
            # Both variants retain the exact same source label; deletion is NOT semantic paraphrasing.
            for variant,text in [('verbatim',base),('word_deletion',' '.join(w for i,w in enumerate(words[:80]) if i%4!=2))]:
                queries.append({'query_id':f'{pid}:q{j}:{variant}','text':text,'variant':variant,'split':split,
                    'relevant_paper_ids':[] if pid in absent else [pid], 'source_paper_id':pid,
                    'source_page':c['page'],'source_chunk_idx':c['chunk_idx'],'source_text':c['text'],
                    'label_basis':'controlled_provenance','negative_label_scope':'source_absent_not_human_semantic_irrelevance'})
    args.output.mkdir(parents=True,exist_ok=True)
    jsonl(args.output/'corpus.jsonl',corpus);jsonl(args.output/'queries.jsonl',queries)
    jsonl(args.output/'manifest.jsonl',manifest)
    with (args.output/'qrels.tsv').open('w',encoding='utf-8',newline='') as f:
        f.write('query_id\tpaper_id\trelevance\n')
        for q in queries:
            for pid in q['relevant_paper_ids']:
                f.write(f'{q["query_id"]}\t{pid}\t1\n')
    # A review sheet for real manual paraphrases; pending rows are never scored automatically.
    with (args.output/'manual_paraphrase_review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['query_id','split','source_paper_id','source_page','source_text','paraphrase','reviewer','approved'])
        writer.writeheader()
        for q in queries:
            if q['variant']=='verbatim':
                writer.writerow({k:q[k] for k in ['query_id','split','source_paper_id','source_page','source_text']})
    write_json(args.output/'dataset_config.json',{'seed':42,'chunk_version':CHUNK_VERSION,'embedding':emb.model_name,
        'verifier':verifier.model_name,'indexed_papers':len(rows)-len(absent),'held_out_papers':len(absent),
        'queries':len(queries),'scope':'passage-to-paper retrieval; cached PaperIR; no PDF parsing or generation evaluation'})
    print(f'DATASET_READY corpus_chunks={len(corpus)} queries={len(queries)}',flush=True)
    return corpus,queries

def bm25_index(chunks):
    postings=collections.defaultdict(list);lengths=[]
    for i,c in enumerate(chunks):
        ts=tokens(c['text']);lengths.append(len(ts))
        for term,tf in collections.Counter(ts).items():postings[term].append((i,tf))
    return postings,lengths

def bm25_search(text,index,np):
    postings,lengths=index;n=len(lengths);avg=sum(lengths)/n;scores=np.zeros(n)
    for term in set(tokens(text)):
        items=postings.get(term,[]);idf=math.log(1+(n-len(items)+.5)/(len(items)+.5))
        for i,tf in items:
            scores[i]+=idf*tf*2.5/(tf+1.5*(.25+.75*lengths[i]/avg))
    return np.argsort(-scores,kind='stable'),scores

def metrics(rows):
    positive=[r for r in rows if r['relevant_paper_ids']];negative=[r for r in rows if not r['relevant_paper_ids']]
    out={'queries':len(rows),'positive_queries':len(positive),'source_absent_queries':len(negative)}
    for k in [1,5,10]:
        out[f'hit_at_{k}']=sum(any(p in r['ranking'][:k] for p in r['relevant_paper_ids']) for r in positive)/len(positive) if positive else None
    out['mrr_at_10']=sum(next((1/(i+1) for i,p in enumerate(r['ranking'][:10]) if p in r['relevant_paper_ids']),0) for r in positive)/len(positive) if positive else None
    times=sorted(r['elapsed_ms'] for r in rows)
    out['latency_p50_ms']=times[len(times)//2] if times else None
    out['latency_p95_ms']=times[min(len(times)-1,int(len(times)*.95))] if times else None
    if rows and rows[0]['method']=='dense_reranker':
        out['accepted_correct_source_rate']=sum(any(p in r['accepted'] for p in r['relevant_paper_ids']) for r in positive)/len(positive) if positive else None
        out['source_absent_acceptance_rate']=sum(bool(r['accepted']) for r in negative)/len(negative) if negative else None
    return out

def export_diagnostics(predictions, queries, output):
    lookup={q['query_id']:q for q in queries}
    fields=['query_id','split','variant','category','source_paper_id','top_paper_id',
            'top_score','correct_source_accepted','query_text','human_relevance','reviewer','notes']
    with (output/'review_cases.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for r in predictions:
            if r['method']!='dense_reranker':continue
            q=lookup[r['query_id']];relevant=r['relevant_paper_ids'];top=r['ranking'][0] if r['ranking'] else ''
            correct=any(p in r['accepted'] for p in relevant)
            if not relevant:
                category='source_absent_accepted' if r['accepted'] else 'source_absent_rejected'
            elif top not in relevant:category='source_not_ranked_first'
            elif not correct:category='source_below_threshold'
            else:continue
            writer.writerow({'query_id':q['query_id'],'split':q['split'],'variant':q['variant'],
                'category':category,'source_paper_id':q['source_paper_id'],'top_paper_id':top,
                'top_score':r['scores'].get(top,''),'correct_source_accepted':correct,'query_text':q['text']})
    # Calibration diagnostics use validation only. Never choose a threshold on test labels.
    validation=[r for r in predictions if r['method']=='dense_reranker' and r['split']=='validation']
    with (output/'threshold_sweep_validation.csv').open('w',encoding='utf-8',newline='') as stream:
        fields=['threshold','positive_queries','source_absent_queries','accepted_correct_source_rate','source_absent_acceptance_rate']
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for threshold in [.5,.6,.7,.8,.85,.9,.95]:
            rows=[{**r,'accepted':[pid for pid,score in r['scores'].items() if score>=threshold]} for r in validation]
            values=metrics(rows)
            writer.writerow({'threshold':threshold,**{k:values.get(k) for k in fields if k!='threshold'}})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--prepare',action='store_true',help='Rebuild dataset from cached PaperIR; otherwise reuse portable JSONL files')
    parser.add_argument('--threshold',type=float,default=.5)
    parser.add_argument('--threads',type=int,default=4)
    parser.add_argument('--resume',action='store_true',help='Continue completed queries from an interrupted run with identical inputs/settings')
    parser.add_argument('--manual-reviewed',type=Path,help='Optional completed review CSV; only approved=true rows with a named reviewer are included')
    args=parser.parse_args()
    import numpy as np
    import torch
    from paperguard.memory.embedder import get_embedder
    from paperguard.memory.reranker import get_verifier
    torch.set_num_threads(args.threads)
    emb=get_embedder();verifier=get_verifier()
    if args.prepare:
        if not args.inventory:parser.error('--prepare requires --inventory')
        chunks,queries=prepare(args,emb,verifier)
    else:
        chunks=load_jsonl(args.output/'corpus.jsonl');queries=load_jsonl(args.output/'queries.jsonl')
    if args.manual_reviewed:
        lookup={q['query_id']:q for q in queries if q['variant']=='verbatim'}
        with args.manual_reviewed.open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                if row.get('approved','').strip().lower() not in ('true','1','yes'):continue
                if not row.get('reviewer','').strip() or not row.get('paraphrase','').strip():raise ValueError('Approved rows require text and reviewer')
                q=lookup[row['query_id']]
                text=row['paraphrase'].strip()
                if any(len(tok(text)['input_ids'])>222 for tok in (emb.tokenizer,verifier.tokenizer)):
                    raise ValueError('Manual query exceeds the passage token budget')
                queries.append({**q,'query_id':q['query_id']+':manual','text':text,'variant':'manual_paraphrase','reviewer':row['reviewer']})
    cfg=json.loads((args.output/'dataset_config.json').read_text(encoding='utf-8'))
    if cfg['embedding']!=emb.model_name or cfg['verifier']!=verifier.model_name:raise ValueError('Model mismatch; rebuild dataset')
    # Cache identity includes the complete corpus and embedding model.
    signature=hashlib.sha256((emb.model_name+json.dumps(chunks,sort_keys=True)).encode()).hexdigest()
    cache=args.output/f'embeddings-{signature[:16]}.npy'
    start=time.perf_counter()
    if cache.exists():vectors=np.load(cache)
    else:
        blocks=[]
        for offset in range(0,len(chunks),128):
            blocks.append(emb.encode([c['text'] for c in chunks[offset:offset+128]],batch_size=16))
            print(f'INDEX {min(offset+128,len(chunks))}/{len(chunks)}',flush=True)
        vectors=np.vstack(blocks);np.save(cache,vectors)
    index_seconds=time.perf_counter()-start
    index=bm25_index(chunks);predictions=[]
    prediction_path=args.output/'predictions.jsonl'
    fingerprint=hashlib.sha256(json.dumps({'corpus':signature,'queries':queries,'threshold':args.threshold,
        'verifier':verifier.model_name,'threads':args.threads,'protocol':'source-retrieval-v1'},sort_keys=True).encode()).hexdigest()
    run_path=args.output/'run_config.json'
    if args.resume:
        if not run_path.exists() or json.loads(run_path.read_text(encoding='utf-8'))['fingerprint']!=fingerprint:
            raise ValueError('Cannot resume: corpus/queries/models/settings differ or run_config.json is missing')
        if prediction_path.exists():
            previous=[]
            lines=prediction_path.read_text(encoding='utf-8').splitlines()
            for i,line in enumerate(lines):
                try:previous.append(json.loads(line))
                except json.JSONDecodeError:
                    if i!=len(lines)-1:raise
            groups=collections.defaultdict(list)
            for row in previous:groups[row['query_id']].append(row)
            for group in groups.values():
                if len(group)==3 and {r['method'] for r in group}=={'bm25','dense','dense_reranker'}:
                    predictions.extend(group)
    done={r['query_id'] for r in predictions}
    write_json(run_path,{'fingerprint':fingerprint,'threshold':args.threshold,'threads':args.threads})
    with prediction_path.open('w',encoding='utf-8') as stream:
        for row in predictions:stream.write(json.dumps(row,ensure_ascii=False)+'\n')
        stream.flush()
        for qi,q in enumerate(queries):
            if q['query_id'] in done:continue
            start=time.perf_counter();order,_=bm25_search(q['text'],index,np)
            rows=[{**q,'method':'bm25','ranking':unique_papers(order,chunks)[:10], 'elapsed_ms':(time.perf_counter()-start)*1000}]
            start=time.perf_counter();vec=emb.encode([q['text']])[0];scores=vectors@vec;order=np.argsort(-scores,kind='stable')
            dense_ms=(time.perf_counter()-start)*1000
            rows.append({**q,'method':'dense','ranking':unique_papers(order,chunks)[:10],'elapsed_ms':dense_ms})
            # Production candidate budget: top25 chunks, cosine>=.65, max2/paper, max8 pairs.
            selected=[];counts=collections.Counter()
            for i in order[:25]:
                pid=chunks[int(i)]['paper_id']
                if scores[i]<.65 or counts[pid]>=2:continue
                selected.append(int(i));counts[pid]+=1
                if len(selected)==8:break
            start=time.perf_counter()
            sem=verifier.predict([(q['text'],chunks[i]['text']) for i in selected],batch_size=8)
            by_paper={}
            for i,score in zip(selected,sem):
                pid=chunks[i]['paper_id'];by_paper[pid]=max(by_paper.get(pid,0),score)
            ranking=sorted(by_paper,key=lambda p:(-by_paper[p],p))
            rows.append({**q,'method':'dense_reranker','ranking':ranking,
                'accepted':[p for p in ranking if by_paper[p]>=args.threshold], 'scores':by_paper,
                'verified_pairs':len(selected),'elapsed_ms':dense_ms+(time.perf_counter()-start)*1000})
            for row in rows:
                # Keep prediction exports readable; query text/provenance is in queries.jsonl.
                row={k:v for k,v in row.items() if k not in ('source_text','text')}
                predictions.append(row);stream.write(json.dumps(row,ensure_ascii=False)+'\n')
            stream.flush()
            print(f'QUERY {qi+1}/{len(queries)} {q["query_id"]}',flush=True)
    results={}
    for method in ['bm25','dense','dense_reranker']:
        for split in ['validation','test']:
            for variant in sorted({q['variant'] for q in queries}):
                subset=[r for r in predictions if r['method']==method and r['split']==split and r['variant']==variant]
                if subset:results[f'{method}/{split}/{variant}']=metrics(subset)
    write_json(args.output/'metrics.json',{'dataset':cfg,'threshold':args.threshold,'retrieval_floor':.65,
        'max_candidates':8,'index_load_or_build_seconds':index_seconds,'python':sys.version,'torch':torch.__version__,
        'device':'cpu','threads':args.threads,'embedding':emb.model_name,'verifier':verifier.model_name,'results':results})
    export_diagnostics(predictions,queries,args.output)
    lines=['# Memory retrieval benchmark results','',
        'Controlled passage-to-paper retrieval on existing group papers. No Gemini/API calls.',
        'Word deletion is a deterministic lexical perturbation, not human-validated paraphrasing.',
        'Source-absent acceptance is a diagnostic proxy, not a human-labeled semantic false-positive rate.',
        'One query has one provenance source; other genuinely relevant papers may be unlabeled.',
        'Latency includes query embedding/search/reranking as applicable; excludes model loading, corpus embedding, PDF parsing and generation.','',
        '| Method / split / variant | N+ | N absent | Hit@1 | Hit@5 | MRR@10 | p50 ms | p95 ms |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,r in results.items():
        lines.append(f'| {name} | {r["positive_queries"]} | {r["source_absent_queries"]} | {number(r["hit_at_1"])} | {number(r["hit_at_5"])} | {number(r["mrr_at_10"])} | {number(r["latency_p50_ms"],1)} | {number(r["latency_p95_ms"],1)} |')
    lines+=['','## Acceptance at semantic threshold '+str(args.threshold),'']
    for name,r in results.items():
        if 'accepted_correct_source_rate' in r:lines.append(f'- {name}: correct source accepted = {number(r["accepted_correct_source_rate"])}; source-absent acceptance = {number(r["source_absent_acceptance_rate"])}.')
    (args.output/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('COMPLETE '+str(args.output/'RESULTS.md'),flush=True)

if __name__=='__main__':main()
