"""Opt-in trusted synthetic file adapter. No real customer data or automatic approval."""
from hashlib import sha256
from domains.import_preview import process
from infrastructure.synthetic_import_store import canonical,digest_rows

def scoped_id(profile,value,kind):
    return "SYN-"+sha256(f"{profile}:{kind}:{value}".encode()).hexdigest()[:60]

def preview_file(path,profile,approved_mapping=None):
    records,issues,receipt=process(path,profile,approved_mapping=approved_mapping)
    if issues or receipt["duplicates"] or not records:
        raise ValueError("Quarantined or duplicate rows; no commit")
    rows=[]
    for r in records:
        rows.append(canonical({
            "id":scoped_id(profile,r["id"],"transaction"),
            "customer":scoped_id(profile,r["customer"],"customer"),
            "date":r["date"],"net":r["net"],"cogs":r["cogs"],
            "classification":"SYNTHETIC","kind":r["kind"],
            "original":scoped_id(profile,r["original"],"transaction") if r["original"] else "",
            "gross":r["gross"],"discount":r["discount"],"file_sha256":r["file_sha256"],
            "source_id":r["source_id"],"source":profile,"row":r["row"],
            "mapping_version":r["mapping_version"],"source_currency":r["source_currency"],
            "time_precision":"DATE_ONLY"}))
    return rows,dict(receipt,approval_digest=digest_rows(rows))

def commit_file(store,batch,path,profile,approved_digest,approved_mapping=None):
    rows,receipt=preview_file(path,profile,approved_mapping)
    if receipt["approval_digest"]!=approved_digest:
        raise ValueError("Preview changed")
    # Caller is a trusted synthetic test harness with an active Core unit of work.
    return store.commit(batch,rows,approved_digest)

