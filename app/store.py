"""Durable local plan and append-only application audit ledger; atomic decisions."""
import sqlite3, json, os, uuid
from datetime import datetime, timezone
from pathlib import Path
from contextlib import contextmanager

class Conflict(Exception): pass
class Missing(Exception): pass

def now(): return datetime.now(timezone.utc).isoformat()
@contextmanager
def db():
    path=os.getenv('DB_PATH','var/plans.db'); Path(path).parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(path,timeout=10); conn.row_factory=sqlite3.Row
    try:
        conn.execute('PRAGMA journal_mode=WAL'); conn.execute('PRAGMA foreign_keys=ON'); conn.execute('PRAGMA busy_timeout=10000')
        yield conn; conn.commit()
    except BaseException: conn.rollback(); raise
    finally: conn.close()

def init():
    with db() as c: c.executescript('''CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, idem TEXT NOT NULL, request_hash TEXT NOT NULL, status TEXT NOT NULL, body TEXT NOT NULL, creator TEXT NOT NULL, created TEXT NOT NULL, UNIQUE(tenant,idem));
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, plan_id TEXT NOT NULL REFERENCES plans(id), actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL, created TEXT NOT NULL);''')

def record(row): return dict(id=row['id'],status=row['status'],created=row['created'],creator=row['creator'],result=json.loads(row['body']))
def lookup(tenant,idem,request_hash):
    with db() as c:
        row=c.execute('SELECT * FROM plans WHERE tenant=? AND idem=?',(tenant,idem)).fetchone()
        if row and row['request_hash']!=request_hash: raise Conflict('Idempotency key reused with different request')
        return record(row) if row else None

def save(tenant,idem,request_hash,actor,body):
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); row=c.execute('SELECT * FROM plans WHERE tenant=? AND idem=?',(tenant,idem)).fetchone()
        if row:
            if row['request_hash']!=request_hash: raise Conflict('Idempotency key reused with different request')
            return record(row)
        ident=str(uuid.uuid4()); created=now()
        # Keep raw snapshot internal to processing; expose source evidence and digest instead.
        body={k:v for k,v in body.items() if k not in ('snapshot','tenant','status')}
        status='pending_approval' if body['evaluation']['passed'] else ('infeasible' if not body['optimization']['selected'] else 'validation_failed')
        c.execute('INSERT INTO plans VALUES(?,?,?,?,?,?,?,?)',(ident,tenant,idem,request_hash,status,json.dumps(body,allow_nan=False),actor,created))
        c.execute('INSERT INTO audit(plan_id,actor,action,detail,created) VALUES(?,?,?,?,?)',(ident,actor,'created',status,created))
        return record(c.execute('SELECT * FROM plans WHERE id=?',(ident,)).fetchone())

def get(tenant,ident):
    with db() as c:
        row=c.execute('SELECT * FROM plans WHERE tenant=? AND id=?',(tenant,ident)).fetchone()
        if not row: raise Missing('Plan not found')
        out=record(row); out['audit']=[dict(r) for r in c.execute('SELECT actor,action,detail,created FROM audit WHERE plan_id=? ORDER BY seq',(ident,))]; return out

def decide(tenant,ident,actor,approval,reason):
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); row=c.execute('SELECT * FROM plans WHERE tenant=? AND id=?',(tenant,ident)).fetchone()
        if not row: raise Missing('Plan not found')
        if row['creator']==actor: raise Conflict('Creator cannot approve or reject own plan')
        if row['status']!='pending_approval': raise Conflict('Plan is not awaiting approval')
        status='approved' if approval else 'rejected'
        c.execute('UPDATE plans SET status=? WHERE id=?',(status,ident)); c.execute('INSERT INTO audit(plan_id,actor,action,detail,created) VALUES(?,?,?,?,?)',(ident,actor,status,reason,now()))
    return get(tenant,ident)
