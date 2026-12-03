"""Replay the exact logical 3,000 rows of the stage-3 fixtures in PostgreSQL."""
import csv,json,zipfile
from dataclasses import dataclass
from datetime import date,datetime,timedelta,timezone
from hashlib import sha256
from xml.sax.saxutils import escape
from uuid import UUID,uuid4,uuid5,NAMESPACE_URL
import pytest
from bootstrap.container import Container
from domains.import_preview import PROFILES,read_rows
from domains.import_events import SyntheticImportRecorded
from infrastructure.synthetic_import_file import preview_file,commit_file
from infrastructure.synthetic_import_store import SyntheticImportStore
from infrastructure.in08_outcome_contract import export_batch

# Fingerprints computed by reading the recovered original stage-3 files.
EXPECTED={
"A":("4131e71837166b4c5cf6a5b6ca91012d1931fcdec773b0e2c52a3a03a8a6f097",1400420000,840252000,1000),
"B":("41e636ce23a86399434de386042e91534b7b51a89a2bee179f6da2dadb7177b7",1460350000,876210000,1000),
"C":("59d55d6f988e11370f57ae1def92d19734946d5716b7c3c3d1013604ba094179",1340865000,804519000,950)}
CSV_SHA={"B":"8a82993fbfbab7abe8ec6616e145a1a31f63643d06a892c231d3b206dfaee914",
"C":"d1bc63b5eaec925a521abdd3421c96d19c79b41159fa5684f706b3c844118eee"}
FA=str.maketrans("0123456789","۰۱۲۳۴۵۶۷۸۹")
def make_fixture(tmp,profile):
    j="ABC".index(profile); rows=[PROFILES[profile][0]]
    for i in range(1,1001):
        refund=profile=="C" and i>950
        base=i-950 if refund else i
        gross=(100+((base*7+j*13)%91))*10000
        discount=(base%5)*10000
        net=gross-discount; cogs=net*6//10
        if refund: gross//=2; discount//=2; net//=2; cogs//=2
        day=25 if refund else 1+(base-1)%20
        ds=f"1405/09/{day:02d}".translate(FA) if profile=="A" else (date(2026,11,22)+timedelta(days=day-1)).isoformat()
        vals=[gross,discount,net,cogs]
        vals=[f"{v:,}".translate(FA) for v in vals] if profile=="A" else [v*(10 if profile=="B" else 1) for v in vals]
        rows.append([f"{profile}-{i:04d}",f"SYN-C{base%200:04d}",ds,"REFUND" if refund else "SALE",f"{profile}-{base:04d}" if refund else "",*vals])
    if profile=="A":
        # Minimal standards-conforming XLSX: original cell values, different formatting/ZIP bytes.
        path=tmp/"store_A.xlsx"
        body=[]
        for i,row in enumerate(rows,1):
            cells="".join(f'<c r="{chr(65+j)}{i}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>' for j,v in enumerate(row))
            body.append(f'<row r="{i}">{cells}</row>')
        sheet='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+''.join(body)+'</sheetData></worksheet>'
        with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
            z.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            z.writestr("xl/workbook.xml",'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sales" sheetId="1" r:id="rId1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
            z.writestr("xl/worksheets/sheet1.xml",sheet)
    else:
        path=tmp/f"store_{profile}.csv"
        with path.open("w",encoding="utf-8-sig",newline="") as f: csv.writer(f).writerows(rows)
    raw,digest=read_rows(path)
    logical=sha256(json.dumps([[str(c or "") for c in r] for r in raw],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    assert logical==EXPECTED[profile][0]
    if profile in CSV_SHA: assert digest==CSV_SHA[profile]
    return path

# Mirror of public ReconciledPurchase fields verified on PR120 SHA 4b46767.
@dataclass(frozen=True)
class ReconciledPurchaseFixture:
    activity_id:UUID
    source_id:UUID
    net_sales:int
    net_cogs:int
    currency:str="TOMAN"

@pytest.mark.postgres
def test_full_3000_file_ledger_and_contract(postgres_url,tmp_path):
    core=Container(postgres_url); s=SyntheticImportStore(core,uuid4()); run=core.unit_of_work.run
    run(s.init); core.bus.subscribe(SyntheticImportRecorded,s.consume)
    batches=[]
    for profile in "ABC":
        path=make_fixture(tmp_path,profile)
        rows,receipt=preview_file(path,profile)
        assert len(rows)==1000 and receipt["quarantined"]==0
        assert (receipt["totals"]["net"],receipt["totals"]["cogs"])==EXPECTED[profile][1:3]
        b=uuid4(); digest=receipt["approval_digest"]
        assert run(lambda:commit_file(s,b,path,profile,digest))
        batches.append((profile,path,b,digest,rows))
    assert run(s.counts)==(3,3000,0)
    start=datetime(2026,11,21,tzinfo=timezone.utc); end=datetime(2026,12,18,tzinfo=timezone.utc)
    def identities(rows):
        return {r["id"]:(uuid5(NAMESPACE_URL,r["customer"]),uuid5(NAMESPACE_URL,r["id"])) for r in rows if r["kind"]=="SALE"}
    def export(b,rows,**kwargs):
        return export_batch(s,b,start=start,end=end,identity_map=identities(rows),fact_factory=ReconciledPurchaseFixture,**kwargs)
    with pytest.raises(ValueError,match="Undelivered"):
        run(lambda:export(batches[0][2],batches[0][4]))
    assert core.outbox_processor.process_pending()==3
    assert run(s.counts)==(3,3000,3)
    allfacts=[]
    for profile,path,b,digest,rows in batches:
        result=run(lambda:export(b,rows))
        assert result["status"]=="INCONCLUSIVE" and result["coverage_ref"] is None and not result["commercial_approval"]
        assert len(result["facts"])==EXPECTED[profile][3]
        assert (result["net_sales"],result["net_cogs"])==EXPECTED[profile][1:3]
        assert sum(f.net_sales for f in result["facts"])==EXPECTED[profile][1]
        assert sum(f.net_cogs for f in result["facts"])==EXPECTED[profile][2]
        allfacts.extend(result["facts"])
        assert not run(lambda:commit_file(s,uuid4(),path,profile,digest))
    assert len(allfacts)==2950 and len({f.source_id for f in allfacts})==2950
    assert core.outbox_processor.process_pending()==0 and run(s.counts)==(3,3000,3)
    assert sum(f.net_sales for f in allfacts)==4201635000
    assert sum(f.net_cogs for f in allfacts)==2520981000
    other=SyntheticImportStore(core,uuid4())
    assert run(other.counts)==(0,0,0)
    with pytest.raises(ValueError,match="Undelivered"):
        run(lambda:export_batch(other,batches[0][2],start=start,end=end,identity_map={},fact_factory=ReconciledPurchaseFixture))
    with pytest.raises(ValueError,match="Incomplete"):
        run(lambda:export_batch(s,batches[0][2],start=start,end=end,identity_map={},fact_factory=ReconciledPurchaseFixture))
    with pytest.raises(ValueError,match="Partial"):
        run(lambda:export_batch(s,batches[0][2],start=start,end=datetime(2026,11,23,tzinfo=timezone.utc),identity_map=identities(batches[0][4]),fact_factory=ReconciledPurchaseFixture))
