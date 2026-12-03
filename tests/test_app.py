import json, importlib.util
import pytest
from fastapi.testclient import TestClient
from app.models import Request, Weights
from app.retrieval import load_snapshot,retrieve
from app.optimizer import optimize,evaluate
from app.workflow import run
from app.main import app

@pytest.fixture(autouse=True)
def config(monkeypatch,tmp_path):
    monkeypatch.setenv('GRAPH_BACKEND','json'); monkeypatch.setenv('WORKFLOW_BACKEND','direct'); monkeypatch.setenv('DB_PATH',str(tmp_path/'db.sqlite')); monkeypatch.delenv('LLM_API_KEY',raising=False)
    monkeypatch.setenv('API_IDENTITIES_JSON',json.dumps([dict(token='operator-test-token',actor='a',tenant='demo',role='operator'),dict(token='approver-test-token',actor='b',tenant='demo',role='approver'),dict(token='other-tenant-token',actor='c',tenant='other',role='viewer'),dict(token='same-actor-approver',actor='a',tenant='demo',role='approver')]))

def test_graph_paths():
    evidence=retrieve(load_snapshot('demo'),'conversion'); assert evidence['evidence']; assert all(len(f['path'])<=3 and f['source'].startswith('synthetic:') for f in evidence['evidence']); assert any(len(f['path'])>1 for f in evidence['evidence'])
def test_tenant():
    with pytest.raises(PermissionError):load_snapshot('other')
def test_optimizer():
    snap=load_snapshot('demo'); r=Request(); result=optimize(snap,r); a=result['selected']['allocation']; assert sum(a.values())<=r.budget; assert 'restricted' not in a; assert evaluate(snap,r,a)==result['selected']['metrics']; assert optimize(snap,r)==result
    assert evaluate(snap,r,{'loyal':-100}) is None
    assert evaluate(snap,r,{'restricted':100}) is None
    assert evaluate(snap,r,{'loyal':10000}) is None

def test_overlap():
    s=load_snapshot('demo'); r=Request(); a={'loyal':100,'intent':100}; m=evaluate(s,r,a); assert m['overlap_loss']>0; s.overlaps=[]; assert evaluate(s,r,a)['reach']>m['reach']
def test_no_feasible(): assert run('demo',Request(max_risk=0))['status']=='infeasible'
def test_weight_validation():
    with pytest.raises(ValueError):Weights(conversion=0,reach=0,efficiency=0,safety=0)
    with pytest.raises(ValueError):Request(budget=101)

def test_native_graph(monkeypatch):
    if not importlib.util.find_spec('langgraph'): pytest.skip('LangGraph not installed in local environment')
    expected=run('demo',Request()); monkeypatch.setenv('WORKFLOW_BACKEND','langgraph'); actual=run('demo',Request()); assert actual==expected

def test_lifecycle():
    op={'Authorization':'Bearer operator-test-token','Idempotency-Key':'key-123456'}; ap={'Authorization':'Bearer approver-test-token'}; other={'Authorization':'Bearer other-tenant-token'}; same={'Authorization':'Bearer same-actor-approver'}
    with TestClient(app) as c:
        assert c.get('/healthz').status_code==200
        assert c.post('/v1/plans',json={},headers={**ap,'Idempotency-Key':'key-123456'}).status_code==403
        p=c.post('/v1/plans',json={},headers=op); assert p.status_code==201,p.text; ident=p.json()['id']; url='/v1/plans/'+ident
        assert c.post('/v1/plans',json={},headers=op).json()['id']==ident
        assert c.post('/v1/plans',json={'budget':200},headers=op).status_code==409
        assert c.get(url,headers=other).status_code==404; assert c.get(url).status_code==401
        assert c.get(url+'/export',headers=op).status_code==409
        decision={'approve':True,'reason':'Reviewed modeled tradeoffs'}
        assert c.post(url+'/decision',json=decision,headers=op).status_code==403
        assert c.post(url+'/decision',json=decision,headers=same).status_code==409
        assert c.post(url+'/decision',json=decision,headers=ap).json()['status']=='approved'
        assert c.post(url+'/decision',json=decision,headers=ap).status_code==409
        assert c.get(url+'/export',headers=op).json()['activation_performed'] is False
        assert len(c.get(url,headers=op).json()['audit'])==2
