import json
import httpx
import pytest
from paperguard.memory.explainer import explain_match, explanation_key, attach_rag_settings, DEFAULT_GEMINI_MODEL

EV={'evidence_id':'e1','query_snippet':'This is the original query passage.', 'match_snippet':'This is the original source passage.', 'bbox':[1,2,3,4]}
MATCH={'paper_id':'p','evidence':[EV]}
VALID={'summary':'Compared passages.', 'limitations':'Only these passages.', 'claims':[{'evidence_id':'e1','explanation':'Shared wording.', 'query_quote':'the original query passage', 'match_quote':'the original source passage'}]}

def response(status=200):
    return httpx.Response(status,request=httpx.Request('POST','https://example.test'),json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(VALID)}]}}]})

def test_two_busy_responses_then_success_keep_one_pair_and_strip_metadata(monkeypatch):
    waits=[];monkeypatch.setattr('paperguard.memory.explainer.time.sleep',waits.append)
    class Client:
        calls=[]
        def post(self,url,**kwargs):
            self.calls.append(kwargs)
            return response(503 if len(self.calls)<3 else 200)
    client=Client();got=explain_match(MATCH,{'gemini_api_key':'fixture'},client=client)
    assert got['claims'][0]['evidence_id']=='e1'
    assert len(client.calls)==3 and len(waits)==2 and waits[1]>=2
    payload=json.loads(client.calls[0]['json']['contents'][0]['parts'][0]['text'].split('\n',1)[1])
    assert len(payload)==1 and set(payload[0])=={'evidence_id','query_snippet','match_snippet'}

def test_multi_pair_request_rejected_before_network():
    with pytest.raises(ValueError,match='một cặp'):
        explain_match({'paper_id':'p','evidence':[EV,EV]}, {'gemini_api_key':'fixture'})

def test_cache_key_stable_after_attaching_explanation_and_invalidates_on_model_change():
    ev=dict(EV);match={'paper_id':'p','evidence':[ev]}
    key=explanation_key(match,DEFAULT_GEMINI_MODEL)
    ev['explanation']={'cache_key':key}
    assert explanation_key(match,DEFAULT_GEMINI_MODEL)==key
    attach_rag_settings({'matches':[match]}, {'gemini_api_key':'fixture'})
    assert 'explanation' in ev
    attach_rag_settings({'matches':[match]}, {'gemini_api_key':'fixture','llm_model':'different-model'})
    assert 'explanation' not in ev

def test_long_retry_after_is_not_ignored(monkeypatch):
    monkeypatch.setattr('paperguard.memory.explainer.time.sleep',lambda _:pytest.fail('must not sleep'))
    class Client:
        def post(self,*a,**kw):
            r=response(503);r.headers['Retry-After']='120';return r
    with pytest.raises(RuntimeError):explain_match(MATCH,{'gemini_api_key':'fixture'},client=Client())


def test_protocol_disconnect_is_retried_then_validated(monkeypatch):
    monkeypatch.setattr("paperguard.memory.explainer.time.sleep",lambda _:None)
    class Client:
        calls=0
        def post(self,*a,**kw):
            self.calls+=1
            if self.calls==1:raise httpx.RemoteProtocolError("server disconnected")
            return response()
    c=Client();result=explain_match(MATCH,{"gemini_api_key":"fixture"},client=c)
    assert c.calls==2 and result["mode"]=="llm"
