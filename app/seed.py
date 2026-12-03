"""Seed an empty demo tenant in Neo4j. No destructive updates."""
import os
from app.retrieval import ROOT
from app.models import Snapshot

def main():
    from neo4j import GraphDatabase
    snap=Snapshot.model_validate_json((ROOT/'data/audiences.json').read_text()); t=snap.tenant
    with GraphDatabase.driver(os.environ['NEO4J_URI'],auth=(os.environ['NEO4J_USER'],os.environ['NEO4J_PASSWORD'])) as d:
        with d.session(database=os.getenv('NEO4J_DATABASE','neo4j')) as s:
            for query in ['CREATE CONSTRAINT dataset_tenant IF NOT EXISTS FOR (d:Dataset) REQUIRE d.tenant IS UNIQUE','CREATE CONSTRAINT segment_key IF NOT EXISTS FOR (s:Segment) REQUIRE (s.tenant,s.id) IS UNIQUE','CREATE CONSTRAINT topic_key IF NOT EXISTS FOR (t:Topic) REQUIRE (t.tenant,t.name) IS UNIQUE','CREATE CONSTRAINT fact_key IF NOT EXISTS FOR (f:Fact) REQUIRE (f.tenant,f.id) IS UNIQUE']:
                s.run(query).consume()
            def write(tx):
                if tx.run('MATCH (d:Dataset {tenant:$t}) RETURN d',t=t).single(): raise RuntimeError('Demo dataset already exists; refusing overwrite')
                tx.run('CREATE (d:Dataset {tenant:$t,version:$v})',t=t,v=snap.version).consume()
                for seg in snap.segments:
                    tx.run('MATCH (d:Dataset {tenant:$t}) CREATE (s:Segment {tenant:$t}) SET s += $props CREATE (d)-[:HAS_SEGMENT]->(s)',t=t,props=seg.model_dump()).consume()
                for o in snap.overlaps:
                    tx.run('MATCH (a:Segment {tenant:$t,id:$a}),(b:Segment {tenant:$t,id:$b}) CREATE (a)-[:OVERLAPS {fraction:$fraction}]->(b)',t=t,**o.model_dump()).consume()
                for i,f in enumerate(snap.facts):
                    tx.run('MATCH (s:Segment {tenant:$t,id:$segment}) MERGE (topic:Topic {tenant:$t,name:$topic}) CREATE (f:Fact {tenant:$t,id:$id,source:$source,text:$text}) CREATE (s)-[:SUPPORTED_BY]->(f)-[:ABOUT]->(topic)',t=t,id=str(i),**f.model_dump()).consume()
            s.execute_write(write)
if __name__=='__main__': main()
