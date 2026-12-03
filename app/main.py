import os, json, hashlib, secrets, logging, threading
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from app.models import Request,Decision
from app import store,workflow

log=logging.getLogger(__name__); STATIC=Path(__file__).parent/'static'; slots=threading.BoundedSemaphore(2)
@asynccontextmanager
async def lifespan(app):
    store.init(); credentials(); yield
app=FastAPI(title='AudienceOptimizer AI',version='1.0.0',docs_url=None,redoc_url=None,lifespan=lifespan)

def credentials():
    raw=os.getenv('API_IDENTITIES_JSON')
    if not raw: raise RuntimeError('Set API_IDENTITIES_JSON to configure API identities')
    users=json.loads(raw)
    if not isinstance(users,list) or not users: raise RuntimeError('No identities configured')
    seen=set()
    for u in users:
        if not all(isinstance(u.get(k),str) and u[k] for k in ('token','actor','tenant','role')) or u['role'] not in ('operator','approver','viewer') or len(u['token'])<16 or u['token'] in seen: raise RuntimeError('Invalid identity configuration')
        seen.add(u['token'])
    return users

def identity(authorization:str=Header(default='')):
    token=authorization[7:] if authorization.startswith('Bearer ') else ''
    if len(token)>1024: raise HTTPException(401,'Unauthorized')
    for u in credentials():
        if secrets.compare_digest(token.encode(),u['token'].encode()): return {k:v for k,v in u.items() if k!='token'}
    raise HTTPException(401,'Unauthorized')

def require(user,role):
    if user['role']!=role: raise HTTPException(403,'Insufficient role')
@app.exception_handler(store.Conflict)
def conflict(req,exc): return JSONResponse(status_code=409,content={'detail':str(exc)})
@app.exception_handler(store.Missing)
def missing(req,exc): return JSONResponse(status_code=404,content={'detail':str(exc)})
@app.middleware('http')
async def headers(req,call_next):
    res=await call_next(req); res.headers['X-Content-Type-Options']='nosniff'; res.headers['Cache-Control']='no-store'; res.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'"; return res
@app.get('/',include_in_schema=False)
def index(): return FileResponse(STATIC/'index.html')
@app.get('/assets/{name}',include_in_schema=False)
def assets(name:str):
    if name not in ('app.js','style.css'): raise HTTPException(404)
    return FileResponse(STATIC/name)
@app.get('/healthz')
def health(): return {'status':'ok'}
@app.get('/readyz')
def ready():
    try:
        with store.db() as c: c.execute('SELECT 1 FROM plans LIMIT 1')
        return {'status':'ready','scope':'local ledger only'}
    except Exception: raise HTTPException(503,'Ledger unavailable')
@app.post('/v1/plans',status_code=201)
def create(request:Request,idempotency_key:str=Header(min_length=8,max_length=128),user=Depends(identity)):
    require(user,'operator'); digest=hashlib.sha256(json.dumps(request.model_dump(),sort_keys=True).encode()).hexdigest(); tenant=user['tenant']
    prior=store.lookup(tenant,idempotency_key,digest)
    if prior: return prior
    if not slots.acquire(blocking=False): raise HTTPException(429,'Optimizer busy; retry with same key',headers={'Retry-After':'5'})
    try:
        result=workflow.run(tenant,request)
        return store.save(tenant,idempotency_key,digest,user['actor'],result)
    except PermissionError: raise HTTPException(403,'Dataset unavailable')
    except ValueError as exc: raise HTTPException(422,'Invalid dataset or optimization exceeds supported search bounds') from exc
    except (store.Conflict,store.Missing): raise
    except Exception as exc:
        log.exception('Optimization failed'); raise HTTPException(503,'Optimization backend unavailable') from exc
    finally: slots.release()
@app.get('/v1/plans/{ident}')
def get(ident:str,user=Depends(identity)): return store.get(user['tenant'],ident)
@app.post('/v1/plans/{ident}/decision')
def decide(ident:str,decision:Decision,user=Depends(identity)):
    require(user,'approver'); return store.decide(user['tenant'],ident,user['actor'],decision.approve,decision.reason)
@app.get('/v1/plans/{ident}/export')
def export(ident:str,user=Depends(identity)):
    plan=store.get(user['tenant'],ident)
    if plan['status']!='approved': raise HTTPException(409,'Only approved plans can be exported')
    return {'plan_id':ident,'mode':'simulation_only','allocation':plan['result']['optimization']['selected']['allocation'],'snapshot_sha256':plan['result']['evaluation']['snapshot_sha256'],'activation_performed':False}
