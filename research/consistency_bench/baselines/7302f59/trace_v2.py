import json,sys,collections,contextlib,io
sys.path.insert(0,'.')
import eval_testset as E
import paperguard.consistency as C
from paperguard.consistency import anchor, tables as T
from paperguard.consistency.document import words_from_pdf
cases=[json.loads(l) for l in open('../datasets/Test_Matcher_v2/gt.jsonl',encoding='utf-8')]
res=json.load(open('../datasets/Test_Matcher_v2/eval_current.json'))
rmap={r['id']:r['result'] for r in res}
stage=collections.Counter(); rows=[]
orig_bt=C.build_tables
for c in cases:
    if rmap[c['id']] in ('caught','verified'): continue
    anchor.TRACE=[]; got={}
    def bt(*a,**k):
        t=orig_bt(*a,**k); got['t']=t; return t
    C.build_tables=bt
    try: E.run(c,'C:/tmp/m2v3/distant/ir','../datasets/LNCS_Springer')
    finally: C.build_tables=orig_bt
    e=c.get('edit') or {}
    tv=E.num(e['new']) if e.get('side')=='text' else E.num(c['text']['value'])
    why=[w for s,v,w in anchor.TRACE if E.same(E.num(v),tv) and c['text']['sentence'][:40] in s] or \
        [w for s,v,w in anchor.TRACE if E.same(E.num(v),tv)]
    cell=None
    if c.get('table'):
        cv=E.num(e['new']) if e.get('side')=='table' else E.num(c['table']['value'])
        cell=any(E.same(x.value.value,cv) for t in got['t'] for x in t.cells)
    st=('table_cell_not_read' if cell is False else (why[0] if why else ('no_trace:'+str(len(anchor.TRACE)))))
    stage[(c['comparison'],st)]+=1
    rows.append((c['id'],c['bucket'],rmap[c['id']],st))
for r in rows: print(*r)
print(stage)
