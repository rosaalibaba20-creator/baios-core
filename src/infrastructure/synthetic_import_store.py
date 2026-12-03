"""IN-08 opt-in synthetic ledger rehearsal. No HTTP or production migration."""
from datetime import datetime, UTC
from hashlib import sha256
import json
import re
from uuid import UUID, uuid5, NAMESPACE_URL
from domains.import_events import SyntheticImportRecorded
from infrastructure.outbox.outbox_message import OutboxMessage

def canonical(row):
    basic={"id","customer","date","net","cogs","classification"}
    extended={"kind","original","gross","discount","file_sha256","source_id","source","row","mapping_version","source_currency","time_precision"}
    if set(row) not in (basic,basic|extended):
        raise ValueError("Invalid schema")
    if row["classification"] != "SYNTHETIC":
        raise ValueError("Synthetic only")
    if not all(isinstance(row[k],str) and re.fullmatch(r"SYN-[A-Za-z0-9_-]{1,60}",row[k]) for k in ("id","customer")):
        raise ValueError("Synthetic identifier required")
    if not all(type(row[k]) is int and 0<=row[k]<=2**63-1 for k in ("net","cogs")):
        raise ValueError("Invalid TOMAN amount")
    if "kind" in row:
        if row["kind"] not in ("SALE","REFUND") or (row["kind"]=="SALE" and row["original"]!="") or (row["kind"]=="REFUND" and not re.fullmatch(r"SYN-[A-Za-z0-9_-]{1,60}",row["original"])):
            raise ValueError("Invalid reference")
        if not all(type(row[k]) is int and 0<=row[k]<=2**63-1 for k in ("gross","discount")) or row["gross"]-row["discount"]!=row["net"]:
            raise ValueError("Invalid totals")
        if not re.fullmatch(r"[0-9a-f]{64}",row["file_sha256"]) or row["source"] not in ("A","B","C") or row["source_currency"] not in ("IRR","TOMAN") or row["mapping_version"]!="2.0" or row["time_precision"]!="DATE_ONLY" or type(row["row"]) is not int or row["row"]<2:
            raise ValueError("Invalid provenance")
        UUID(row["source_id"])
    when=datetime.fromisoformat(row["date"])
    if when.utcoffset() is None:
        raise ValueError("Timestamp must be aware")
    return dict(row,date=when.astimezone(UTC).isoformat())

def digest_rows(rows):
    return sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def consumer_fact(row, activity_id, source_id):
    """Contract fixture only. No identity mapping, coverage assertion or real IN-05 invocation."""
    row=canonical(row)
    if "kind" in row:
        raise ValueError("Imported transactions require reconciliation and verified identity mapping")
    return {"activity_id":UUID(str(activity_id)),"source_id":UUID(str(source_id)),
            "net_sales":row["net"],"net_cogs":row["cogs"],"currency":"TOMAN"}

class SyntheticImportStore:
    def __init__(self,core,tenant):
        if core.database_provider.backend!="postgresql":
            raise ValueError("PostgreSQL required")
        self.core=core
        self.session=core.database_provider.session
        self.tenant=UUID(str(tenant))
        scope=getattr(core,"outcome_scope",None)
        if scope is not None:
            scope.require_tenant(self.tenant)

    def active(self):
        if not self.session.is_active():
            raise RuntimeError("Active Core unit of work required")

    def init(self):
        self.active()
        with self.session.cursor() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS in08_synthetic_batch (
                tenant uuid NOT NULL, batch uuid NOT NULL, digest text NOT NULL,
                PRIMARY KEY(tenant,batch), UNIQUE(tenant,digest))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in08_synthetic_sale (
                tenant uuid NOT NULL, external_id text NOT NULL, batch uuid NOT NULL,
                payload text NOT NULL, PRIMARY KEY(tenant,external_id),
                FOREIGN KEY(tenant,batch) REFERENCES in08_synthetic_batch(tenant,batch))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in08_synthetic_projection (
                tenant uuid NOT NULL, batch uuid NOT NULL, digest text NOT NULL,
                PRIMARY KEY(tenant,batch))""")

    def commit(self,batch,rows,approved_digest):
        self.active()
        batch=UUID(str(batch))
        rows=[canonical(r) for r in rows]
        if not 1<=len(rows)<=10000 or len({r["id"] for r in rows})!=len(rows):
            raise ValueError("Invalid batch")
        # Complete-file rehearsal only; reject refunds crossing batch boundaries.
        indexed={r["id"]:r for r in rows}
        refunds={}
        for r in rows:
            if r.get("kind")!="REFUND":
                continue
            original=indexed.get(r["original"])
            if not original or original.get("kind")!="SALE" or original["customer"]!=r["customer"] or original["source"]!=r["source"] or original["date"]>r["date"]:
                raise ValueError("Invalid refund reference")
            totals=refunds.setdefault(r["original"],{k:0 for k in ("gross","discount","net","cogs")})
            for k in totals:
                totals[k]+=r[k]
                if totals[k]>original[k]:
                    raise ValueError("Excess refund")
        actual=digest_rows(rows)
        if actual!=approved_digest:
            raise ValueError("Digest mismatch")
        with self.session.cursor() as c:
            c.execute("""INSERT INTO in08_synthetic_batch VALUES (%s,%s,%s)
                ON CONFLICT DO NOTHING RETURNING batch""",(self.tenant,batch,actual))
            if not c.fetchone():
                c.execute("SELECT batch,digest FROM in08_synthetic_batch WHERE tenant=%s AND (batch=%s OR digest=%s)",(self.tenant,batch,actual))
                matches=c.fetchall()
                if len(matches)==1 and matches[0]["digest"]==actual:
                    return False
                raise ValueError("Conflicting batch")
            for r in sorted(rows,key=lambda x:x["id"]):
                payload=json.dumps(r,sort_keys=True,separators=(",",":"))
                c.execute("""INSERT INTO in08_synthetic_sale VALUES (%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING RETURNING external_id""",(self.tenant,r["id"],batch,payload))
                if not c.fetchone():
                    raise ValueError("Overlapping transaction; reconcile before import")
        event=SyntheticImportRecorded(self.tenant,batch,actual,
            event_id=str(uuid5(NAMESPACE_URL,f"in08:{self.tenant}:{batch}")))
        self.core.outbox_repository.save(OutboxMessage.from_event(event))
        return True

    def consume(self,event):
        self.active()
        if event.tenant!=self.tenant:
            raise PermissionError("Wrong tenant")
        with self.session.cursor() as c:
            c.execute("SELECT digest FROM in08_synthetic_batch WHERE tenant=%s AND batch=%s",(self.tenant,event.batch))
            row=c.fetchone()
            if not row or row["digest"]!=event.digest:
                raise ValueError("Missing evidence")
            c.execute("""INSERT INTO in08_synthetic_projection VALUES (%s,%s,%s)
                ON CONFLICT DO NOTHING""",(self.tenant,event.batch,event.digest))
            c.execute("SELECT digest FROM in08_synthetic_projection WHERE tenant=%s AND batch=%s",(self.tenant,event.batch))
            if c.fetchone()["digest"]!=event.digest:
                raise ValueError("Conflicting evidence")

    def counts(self):
        self.active()
        with self.session.cursor() as c:
            result=[]
            for table in ("in08_synthetic_batch","in08_synthetic_sale","in08_synthetic_projection"):
                c.execute(f"SELECT count(*) AS n FROM {table} WHERE tenant=%s",(self.tenant,))
                result.append(c.fetchone()["n"])
            return tuple(result)
