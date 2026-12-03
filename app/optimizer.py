"""Deterministic bounded exhaustive allocation; no LLM may set spend or bypass policy."""
from itertools import combinations
from math import exp
from app.models import Request, Snapshot

MAX_CANDIDATES=100_000

def eligible(s,r): return s.consent and s.risk<=r.max_risk and s.fatigue<=r.max_fatigue

def evaluate(snapshot,request,allocation):
    spend=sum(allocation.values()); per={}; conversions=0.; risk=0.; fatigue=0.
    for s in snapshot.segments:
        cost=allocation.get(s.id,0)
        if not cost: continue
        if cost < 0 or not isinstance(cost,int): return None
        if not eligible(s,request) or cost%safe_unit(request) or cost>request.unit*s.max_units: return None
        impressions=cost*1000/s.cpm
        reach=s.size*(1-exp(-impressions/s.size))
        if impressions/max(reach,1)>request.max_frequency: return None
        per[s.id]=reach; conversions+=reach*s.cvr*(1-s.fatigue); risk+=cost*s.risk; fatigue+=cost*s.fatigue
    if not spend or spend>request.budget or set(allocation)-{s.id for s in snapshot.segments}: return None
    overlap=sum(o.fraction*min(per.get(o.a,0),per.get(o.b,0)) for o in snapshot.overlaps)
    raw=sum(per.values()); reach=max(max(per.values(),default=0),raw-overlap)
    # Pairwise overlap is a planning approximation, not measured unique reach.
    conversions*=reach/max(raw,1)
    if reach<request.min_reach: return None
    return dict(spend=spend,reach=reach,conversions=conversions,efficiency=conversions/spend,risk=risk/spend,fatigue=fatigue/spend,overlap_loss=raw-reach)

def safe_unit(request): return request.unit

def optimize(snapshot: Snapshot, request: Request):
    segs=[s for s in snapshot.segments if eligible(s,request)]
    candidates=[]; count=0; limit=request.budget//request.unit
    def walk(i,left,a):
        nonlocal count
        if i==len(segs):
            count+=1
            if count>MAX_CANDIDATES: raise ValueError('Search exceeds configured exact-search bound; increase budget unit or reduce segments')
            m=evaluate(snapshot,request,a)
            if m: candidates.append({'allocation':dict(a),'metrics':m})
            return
        s=segs[i]
        for n in range(min(s.max_units,left)+1):
            if n: a[s.id]=n*request.unit
            else: a.pop(s.id,None)
            walk(i+1,left-n,a)
        a.pop(s.id,None)
    walk(0,limit,{})
    if not candidates: return {'selected':None,'alternatives':[],'evaluated':count,'feasible':0}
    w=request.weights.model_dump(); total=sum(w.values()); w={k:v/total for k,v in w.items()}
    scales={k:max(c['metrics'][k] for c in candidates) or 1 for k in ('conversions','reach','efficiency')}
    def utility(c):
        m=c['metrics']; return w['conversion']*m['conversions']/scales['conversions']+w['reach']*m['reach']/scales['reach']+w['efficiency']*m['efficiency']/scales['efficiency']+w['safety']*(1-(m['risk']+m['fatigue'])/2)
    for c in candidates: c['score']=utility(c)
    def key(c): return (c['score'],-c['metrics']['spend'],tuple(sorted(c['allocation'].items())))
    best=max(candidates,key=key)
    # Exact weighted optimum; objective-specific alternatives are not a complete Pareto frontier.
    alternatives=[]; seen={tuple(sorted(best['allocation'].items()))}
    for name,fn in [('maximum_reach',lambda c:c['metrics']['reach']),('maximum_conversion',lambda c:c['metrics']['conversions']),('maximum_efficiency',lambda c:c['metrics']['efficiency']),('minimum_risk',lambda c:-c['metrics']['risk'])]:
        c=max(candidates,key=lambda c:(fn(c),key(c))); signature=tuple(sorted(c['allocation'].items()))
        if signature not in seen: alternatives.append(dict(c,objective=name)); seen.add(signature)
    return dict(selected=best,alternatives=alternatives,evaluated=count,feasible=len(candidates),scales=scales)
