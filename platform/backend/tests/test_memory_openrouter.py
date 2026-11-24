import json
import httpx
import pytest
from paperguard.memory.explainer import explain_match,provider_config,explanation_key,attach_rag_settings,ExplanationServiceError

E={'evidence_id':'e','query_snippet':'This is the original query passage.', 'match_snippet':'This is the original source passage.'}
MATCH={'paper_id':'p','evidence':[E]}
VALID={'summary':'So sánh hai đoạn.', 'limitations':'Chỉ xét hai đoạn.', 'claims':[{'evidence_id':'e','explanation':'Nội dung tương đồng.', 'query_quote':'the original query passage', 'match_quote':'the original source passage'}]}
CFG={'llm_provider':'openrouter','llm_model':'openai/gpt-4.1-mini','openrouter_api_key':'router-fixture'}

class Client:
    def __init__(self,status=200,data=None):self.calls=[];self.status=status;self.data=data
    def post(self,url,**kwargs):
        self.calls.append((url,kwargs))
        body=self.data if self.data is not None else {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(VALID)}}]}
        return httpx.Response(self.status,json=body,request=httpx.Request('POST',url))

def test_openrouter_uses_own_endpoint_key_and_required_schema():
    client=Client();result=explain_match(MATCH,CFG,client=client)
    url,kw=client.calls[0]
    assert url=='https://openrouter.ai/api/v1/chat/completions'
    assert kw['headers']=={'Authorization':'Bearer router-fixture'}
    assert kw['json']['model']=='openai/gpt-4.1-mini'
    assert kw['json']['provider']['require_parameters'] is True
    assert kw['json']['response_format']['json_schema']['strict'] is True
    assert kw['json']['max_tokens']==8192 and kw['timeout']==150
    assert 'store' not in kw['json'] and 'models' not in kw['json']
    assert result['provider']=='openrouter' and result['claims']
    assert 'router-fixture' not in json.dumps(result)

@pytest.mark.parametrize('cfg',[
    {'llm_provider':'openrouter','llm_api_key':'wrong'},
    {'llm_provider':'openrouter','gemini_api_key':'wrong'},
    {'llm_provider':'openai','openrouter_api_key':'wrong'},
    {'llm_provider':'gemini','openrouter_api_key':'wrong'},
])
def test_credentials_never_cross_provider_boundaries(cfg):
    c=Client()
    with pytest.raises(ValueError,match='API_KEY'):explain_match(MATCH,cfg,client=c)
    assert not c.calls

@pytest.mark.parametrize('model',['vendor/model:free','vendor/model-2026.11'])
def test_openrouter_model_ids(model):
    assert provider_config({**CFG,'llm_model':model})[1]==model

@pytest.mark.parametrize('model',['gemini-3.1-flash-lite','vendor/model?key=x','https://evil.test/model','vendor/../x'])
def test_invalid_openrouter_model_ids_rejected(model):
    with pytest.raises(ValueError):provider_config({**CFG,'llm_model':model})

def test_openrouter_env_loaded(monkeypatch):
    from paperguard import config
    monkeypatch.setattr(config,'load_dotenv',lambda:None)
    monkeypatch.setenv('PAPERGUARD_MEMORY_LLM_PROVIDER','openrouter')
    monkeypatch.setenv('PAPERGUARD_MEMORY_LLM_MODEL','openai/gpt-4.1-mini')
    monkeypatch.setenv('PAPERGUARD_OPENROUTER_API_KEY','router-fixture')
    assert provider_config(config.load_settings()['memory'])==('openrouter','openai/gpt-4.1-mini','router-fixture')

def test_provider_change_invalidates_cached_explanation():
    ev=dict(E);single={'paper_id':'p','evidence':[ev]}
    ev['explanation']={'cache_key':explanation_key(single,CFG['llm_model'],'openai')}
    attach_rag_settings({'matches':[single]},CFG)
    assert 'explanation' not in ev

@pytest.mark.parametrize('status',[402,429])
def test_credits_and_rate_limits_reported_without_retry(status):
    c=Client(status,{'error':{'message':'router-fixture must not leak'}})
    with pytest.raises(ExplanationServiceError) as caught:explain_match(MATCH,CFG,client=c)
    assert caught.value.status_code==status and len(c.calls)==1
    assert 'router-fixture' not in str(caught.value)
    assert 'Google' not in str(caught.value)

def test_fabricated_quote_rejected():
    bad=json.loads(json.dumps(VALID));bad['claims'][0]['query_quote']='a fabricated quotation'
    c=Client(data={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(bad)}}]})
    with pytest.raises(RuntimeError):explain_match(MATCH,CFG,client=c)
    assert len(c.calls)==1


@pytest.mark.parametrize('model',['@preset/memory-paper','@preset/memory-paperguard'])
def test_preset_reference_is_forwarded_without_overriding_routing(model):
    client=Client()
    result=explain_match(MATCH,{**CFG,'llm_model':model},client=client)
    payload=client.calls[0][1]['json']
    assert payload['model']==model
    assert 'provider' not in payload and 'models' not in payload
    assert payload['response_format']['json_schema']['strict'] is True
    assert result['model']==model


@pytest.mark.parametrize('model',['@preset/','@preset/../x','@preset/name?key=x','@preset/name with spaces'])
def test_invalid_preset_ids_rejected(model):
    with pytest.raises(ValueError):provider_config({**CFG,'llm_model':model})


def test_configurable_reasoning_and_budget_keep_preset_routing():
    c=Client()
    explain_match(MATCH,{**CFG,'llm_model':'@preset/memory-paperguard','openrouter_max_tokens':'8192','openrouter_reasoning_effort':'low'},client=c)
    payload=c.calls[0][1]['json']
    assert payload['max_tokens']==8192 and payload['reasoning']=={'effort':'low'}
    assert 'provider' not in payload


def test_default_preserves_preset_reasoning():
    c=Client();explain_match(MATCH,CFG,client=c)
    assert 'reasoning' not in c.calls[0][1]['json']


@pytest.mark.parametrize('budget,effort',[('invalid','low'),(100,'low'),(99999,'low'),(4096,'unsupported')])
def test_invalid_generation_options_do_not_send_request(budget,effort):
    c=Client()
    with pytest.raises(ValueError):explain_match(MATCH,{**CFG,'openrouter_max_tokens':budget,'openrouter_reasoning_effort':effort},client=c)
    assert not c.calls


def test_length_finish_is_not_treated_as_valid_json():
    c=Client(data={'choices':[{'finish_reason':'length','message':{'content':json.dumps(VALID)}}]})
    with pytest.raises(RuntimeError) as caught:explain_match(MATCH,CFG,client=c)
    assert str(caught.value.__cause__).endswith(': length')
