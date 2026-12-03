"""Tenant-scoped aggregate knowledge graph, lexical seeds and bounded multi-hop evidence."""
import json, re, os
from pathlib import Path
from collections import defaultdict, deque
from app.models import Snapshot

ROOT=Path(__file__).resolve().parents[1]

def load_snapshot(tenant: str) -> Snapshot:
    if os.getenv('GRAPH_BACKEND','json') == 'neo4j':
        from neo4j import GraphDatabase
        with GraphDatabase.driver(os.environ['NEO4J_URI'], auth=(os.environ['NEO4J_USER'],os.environ['NEO4J_PASSWORD']), connection_timeout=5) as driver:
            with driver.session(database=os.getenv('NEO4J_DATABASE','neo4j')) as session:
                def read(tx):
                    root=tx.run('MATCH (d:Dataset {tenant:$tenant}) RETURN d.version AS version',tenant=tenant).single(strict=True)
                    segments=[dict(r['s']) for r in tx.run('MATCH (:Dataset {tenant:$tenant})-[:HAS_SEGMENT]->(s:Segment {tenant:$tenant}) RETURN s ORDER BY s.id LIMIT 9',tenant=tenant)]
                    for s in segments: s.pop('tenant',None)
                    overlaps=[r.data() for r in tx.run('MATCH (a:Segment {tenant:$tenant})-[o:OVERLAPS]->(b:Segment {tenant:$tenant}) RETURN a.id AS a,b.id AS b,o.fraction AS fraction LIMIT 29',tenant=tenant)]
                    facts=[r.data() for r in tx.run('MATCH (s:Segment {tenant:$tenant})-[:SUPPORTED_BY]->(f:Fact {tenant:$tenant})-[:ABOUT]->(t:Topic {tenant:$tenant}) RETURN s.id AS segment,t.name AS topic,f.source AS source,f.text AS text LIMIT 201',tenant=tenant)]
                    return dict(tenant=tenant,version=root['version'],segments=segments,overlaps=overlaps,facts=facts)
                return Snapshot.model_validate(session.execute_read(read))
    data=Snapshot.model_validate_json((ROOT/'data/audiences.json').read_text())
    if data.tenant!=tenant: raise PermissionError('Dataset unavailable')
    return data

def tokens(text): return set(re.findall(r'[a-z0-9]+',text.lower()))

def retrieve(snapshot: Snapshot, query: str, hops=2):
    graph=defaultdict(set); descriptions={}; sources={}
    def edge(a,b): graph[a].add(b); graph[b].add(a)
    for s in snapshot.segments:
        key='segment:'+s.id; descriptions[key]=s.name+' '+' '.join(s.tags)
        for tag in s.tags:
            t='topic:'+tag; descriptions[t]=tag; edge(key,t)
    for o in snapshot.overlaps: edge('segment:'+o.a,'segment:'+o.b)
    for i,f in enumerate(snapshot.facts):
        k='fact:'+str(i); t='topic:'+f.topic
        descriptions[k]=f.text; descriptions[t]=f.topic; sources[k]=f.source
        edge('segment:'+f.segment,k); edge(k,t)
    q=tokens(query); ranked=sorted(descriptions,key=lambda k:(-len(q & tokens(descriptions[k])),k))
    seeds=[k for k in ranked if q & tokens(descriptions[k])][:8] or ['segment:'+s.id for s in snapshot.segments[:3]]
    queue=deque((k,[k]) for k in seeds); seen=set(seeds); paths={k:[k] for k in seeds}
    while queue:
        node,path=queue.popleft()
        if len(path)-1>=hops: continue
        for neighbor in sorted(graph[node]):
            if neighbor not in seen:
                seen.add(neighbor); paths[neighbor]=path+[neighbor]; queue.append((neighbor,path+[neighbor]))
    evidence=[]
    for k in sorted(seen):
        if k in sources: evidence.append(dict(id=k,source=sources[k],text=descriptions[k],path=paths[k]))
    return dict(seeds=seeds, evidence=evidence, retrieved_segments=sorted(k.split(':',1)[1] for k in seen if k.startswith('segment:')),graph_edges=[list((a,b)) for a in sorted(graph) for b in sorted(graph[a]) if a<b and a in seen and b in seen])
