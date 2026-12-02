import csv
from uuid import uuid4
import pytest
from bootstrap.container import Container
from domains.import_calendar import jalali_date
from domains.import_events import SyntheticImportRecorded
from domains.import_preview import PROFILES
from infrastructure.synthetic_import_file import preview_file,commit_file
from infrastructure.synthetic_import_store import SyntheticImportStore,consumer_fact

def fixture(path,bad=False):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f)
        w.writerow(PROFILES["C"][0])
        w.writerow(["INV-1","C1","2025-03-21","SALE","",100,10,90,60])
        w.writerow(["INV-2","C1","2025-03-22","REFUND","INV-1",20,2,18 if not bad else 19,12])
    return path

def test_calendar():
    assert jalali_date(1403,12,30).isoformat()=="2025-03-20"
    assert jalali_date(1404,1,1).isoformat()=="2025-03-21"
    with pytest.raises(ValueError): jalali_date(1404,12,30)

def test_preview_and_refund(tmp_path):
    rows,receipt=preview_file(fixture(tmp_path/"source.csv"),"C")
    assert len(rows)==2 and receipt["totals"]["net"]==72 and receipt["totals"]["profit"]==24
    assert rows[1]["original"]==rows[0]["id"]
    assert rows[0]["date"]=="2025-03-21T08:30:00+00:00"
    assert rows[0]["time_precision"]=="DATE_ONLY"
    with pytest.raises(ValueError): consumer_fact(rows[0],uuid4(),uuid4())

def test_invalid_file(tmp_path):
    with pytest.raises(ValueError): preview_file(fixture(tmp_path/"bad.csv",True),"C")

@pytest.mark.postgres
def test_file_to_core_outbox(postgres_url,tmp_path):
    core=Container(postgres_url)
    s=SyntheticImportStore(core,uuid4())
    run=core.unit_of_work.run
    run(s.init)
    core.bus.subscribe(SyntheticImportRecorded,s.consume)
    path=fixture(tmp_path/"source.csv")
    _,receipt=preview_file(path,"C")
    batch=uuid4()
    def commit():
        return commit_file(s,batch,path,"C",receipt["approval_digest"])
    with pytest.raises(ValueError):
        run(lambda:commit_file(s,batch,path,"C","incorrect"))
    assert run(s.counts)==(0,0,0)
    assert run(commit)
    assert run(s.counts)==(1,2,0)
    assert core.outbox_processor.process_pending()==1
    assert run(s.counts)==(1,2,1)
    assert not run(commit)
    assert core.outbox_processor.process_pending()==0

