"""Synthetic reconciliation contract for IN-05. Never grants coverage or consent."""
from datetime import datetime
from uuid import UUID, uuid5, NAMESPACE_URL
import json
from infrastructure.synthetic_import_store import canonical,digest_rows

def export_batch(store,batch,*,start,end,identity_map,fact_factory):
    """Trusted test harness only. Map sale id -> (member UUID, activity UUID).
    Only complete batches within the declared interval are supported.
    Consumer must verify identity, consent, experiment, coverage and costs separately.
    """
    store.active()
    batch=UUID(str(batch))
    if any(not isinstance(x,datetime) or x.utcoffset() is None for x in (start,end)) or start>=end:
        raise ValueError("Invalid window")
    with store.session.cursor() as c:
        c.execute("""SELECT b.digest FROM in08_synthetic_batch b
            JOIN in08_synthetic_projection p ON p.tenant=b.tenant AND p.batch=b.batch AND p.digest=b.digest
            WHERE b.tenant=%s AND b.batch=%s""",(store.tenant,batch))
        evidence=c.fetchone()
        if not evidence:
            raise ValueError("Undelivered or absent batch")
        c.execute("SELECT payload FROM in08_synthetic_sale WHERE tenant=%s AND batch=%s",(store.tenant,batch))
        rows=[canonical(json.loads(r["payload"])) for r in c.fetchall()]
    rows.sort(key=lambda r:r.get("row",0))
    if not rows or any("kind" not in r for r in rows) or digest_rows(rows)!=evidence["digest"]:
        raise ValueError("Unverified batch digest")
    if any(not start<=datetime.fromisoformat(r["date"])<end for r in rows):
        raise ValueError("Partial observation window unsupported")
    sales={r["id"]:r for r in rows if r["kind"]=="SALE"}
    if set(identity_map)!=set(sales):
        raise ValueError("Incomplete or extra identity mapping")
    amounts={k:[v["net"],v["cogs"]] for k,v in sales.items()}
    for r in rows:
        if r["kind"]=="REFUND":
            if r["original"] not in sales or sales[r["original"]]["customer"]!=r["customer"]:
                raise ValueError("Invalid refund")
            amounts[r["original"]][0]-=r["net"]
            amounts[r["original"]][1]-=r["cogs"]
    facts=[]; activities=set(); members={}; member_refs={}
    for k,v in sales.items():
        member,activity=map(lambda x:UUID(str(x)),identity_map[k])
        customer=v["customer"]
        if activity in activities or (customer in members and members[customer]!=member) or (member in member_refs and member_refs[member]!=customer):
            raise ValueError("Conflicting synthetic identity")
        activities.add(activity); members[customer]=member; member_refs[member]=customer
        net,cogs=amounts[k]
        if min(net,cogs)<0:
            raise ValueError("Excess refund")
        source=uuid5(NAMESPACE_URL,f"in08:{store.tenant}:{k}")
        facts.append(fact_factory(activity_id=activity,source_id=source,net_sales=net,net_cogs=cogs,currency="TOMAN"))
    return {"status":"INCONCLUSIVE","reason":"independent_coverage_and_identity_unverified",
            "coverage_ref":None,"facts":facts,"batch_digest":evidence["digest"],
            "net_sales":sum(x[0] for x in amounts.values()),"net_cogs":sum(x[1] for x in amounts.values()),
            "commercial_approval":False}
