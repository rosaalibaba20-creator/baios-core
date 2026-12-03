"""IN08 local synthetic preview; explicit approved fixture profiles, no production writes."""
import csv, json, re, hashlib, zipfile, io, argparse
from pathlib import Path
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from xml.etree import ElementTree as ET
from uuid import uuid5,NAMESPACE_URL
from domains.import_calendar import jalali_date
DIGITS=str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')
FIELDS=['id','customer','date','kind','original','gross','discount','net','cogs']
PROFILES={'A':(['شماره سند','کد مشتری','تاریخ','نوع','مرجع','ناخالص','تخفیف','خالص','بهای کالا'],'TOMAN','JALALI'), 'B':(['Invoice','CustomerID','Date','Type','OriginalInvoice','Gross','Discount','NetSales','COGS'],'IRR','GREGORIAN'), 'C':(['receipt_no','buyer','sold_on','operation','parent_receipt','total','rebate','paid','cost'],'TOMAN','GREGORIAN')}
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def digest(b): return hashlib.sha256(b).hexdigest()
def require(x,reason):
 if not x: raise ValueError(reason)
def money(x, currency):
 s=str(x).translate(DIGITS).strip(); require(re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:[,٬][0-9]{3})+)',s),'INVALID_MONEY')
 n=int(s.replace(',','').replace('٬','')); require(n<=2**63-1,'MONEY_OVERFLOW'); require(currency in ('IRR','TOMAN'),'UNKNOWN_CURRENCY'); require(currency!='IRR' or n%10==0,'FRACTIONAL_TOMAN'); return n//10 if currency=='IRR' else n
def timestamp(x,cal):
 s=str(x).translate(DIGITS).strip()
 if cal=='JALALI':
  m=re.fullmatch(r'([0-9]{4})/([0-9]{2})/([0-9]{2})',s); require(m,'INVALID_JALALI_DATE'); d=jalali_date(*map(int,m.groups()))
 else:
  require(cal=='GREGORIAN','UNKNOWN_CALENDAR'); require(re.fullmatch(r'\d{4}-\d{2}-\d{2}',s),'INVALID_DATE'); d=date.fromisoformat(s)
 return datetime(d.year,d.month,d.day,12,tzinfo=ZoneInfo('Asia/Tehran')).isoformat()
def shared_string(shared, value):
 require(isinstance(value,str) and re.fullmatch(r'[0-9]{1,10}',value),'INVALID_SHARED_STRING_INDEX')
 index=int(value); require(index<len(shared),'INVALID_SHARED_STRING_INDEX'); return shared[index]
def read_rows(path):
 p=Path(path);
 with p.open('rb') as f: b=f.read(5_000_001)
 require(len(b)<=5_000_000,'FILE_LIMIT')
 if p.suffix.lower()=='.csv':
  rows=list(csv.reader(io.StringIO(b.decode('utf-8-sig')),strict=True))
 elif p.suffix.lower()=='.xlsx':
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   names=z.namelist(); require(len(names)==len(set(names)) and all(not n.startswith(('/', '\\')) and '..' not in n.replace('\\','/').split('/') for n in names),'UNSAFE_ARCHIVE_PATH'); require(len(names)<=100 and sum(i.file_size for i in z.infolist())<=20_000_000,'ARCHIVE_LIMIT'); require(not any(i.flag_bits&1 for i in z.infolist()),'ENCRYPTED'); require(not any(any(t in n.lower() for t in ('vbaproject','externallink','embedding','activex')) for n in names),'UNSAFE_XLSX'); require('xl/worksheets/sheet1.xml' in names and len([n for n in names if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',n)])==1,'SHEET_LIMIT')
   def xml(n):
    raw=z.read(n); require(b'\x00' not in raw and b'<!DOCTYPE' not in raw.upper() and b'<!ENTITY' not in raw.upper(),'UNSAFE_XML'); return ET.fromstring(raw)
   for n in names:
    if n.endswith('.rels'):
     require(not any(e.get('TargetMode','').lower()=='external' for e in xml(n).iter()),'EXTERNAL_RELATIONSHIP')
   shared=[''.join(t.text or '' for t in si.findall('.//m:t',NS)) for si in xml('xl/sharedStrings.xml').findall('m:si',NS)] if 'xl/sharedStrings.xml' in names else []
   rows=[]
   for r in xml('xl/worksheets/sheet1.xml').findall('.//m:sheetData/m:row',NS):
    row=['']*9
    seen=set()
    for c in r.findall('m:c',NS):
     col=re.match(r'([A-Z]+)',c.attrib['r'])[1]; require(len(col)==1 and col in 'ABCDEFGHI' and col not in seen,'COLUMN_LIMIT_OR_DUPLICATE'); seen.add(col); v=c.find('m:v',NS); val=v.text if v is not None else ''; typ=c.get('t'); val=shared_string(shared,val) if typ=='s' else ''.join(t.text or '' for t in c.findall('.//m:t',NS)) if typ=='inlineStr' else val
     row[ord(col)-65]='=FORMULA' if c.find('m:f',NS) is not None else val
    rows.append(row)
 else: raise ValueError('UNSUPPORTED_FORMAT')
 require(1<=len(rows)<=10001,'ROW_LIMIT'); return rows,digest(b)
def normalize(row,profile):
 require(len(row)==9,'ROW_WIDTH'); require(not any(str(v).lstrip().startswith(('=','+','-','@')) for v in row),'UNSAFE_CELL'); d=dict(zip(FIELDS,row)); _,currency,cal=PROFILES[profile]
 for k in ('id','customer'):
  d[k]=str(d[k]).strip(); require(re.fullmatch(r'[A-Za-z0-9_-]{1,64}',d[k]),'INVALID_ID')
 d['original']=str(d['original'] or '').strip(); d['kind']=str(d['kind']).strip(); require(d['kind'] in ('SALE','REFUND'),'INVALID_KIND'); require((d['kind']=='SALE' and not d['original']) or (d['kind']=='REFUND' and re.fullmatch(r'[A-Za-z0-9_-]{1,64}',d['original'])),'INVALID_REFERENCE')
 d['date']=timestamp(d['date'],cal)
 for k in ('gross','discount','net','cogs'): d[k]=money(d[k],currency)
 require(d['gross']-d['discount']==d['net'],'TOTAL_MISMATCH'); return d
def suggest_mapping(headers):
 def key(s): return re.sub(r'[\s_]+','',str(s).strip().casefold().replace('ي','ی').replace('ك','ک'))
 aliases={f:{key(f),*(key(p[0][i]) for p in PROFILES.values())} for i,f in enumerate(FIELDS)}
 result={}
 for i,h in enumerate(headers):
  matches=[f for f,a in aliases.items() if key(h) in a]
  if len(matches)==1 and matches[0] not in result: result[matches[0]]=i
  else: return None
 return result if len(headers)==len(FIELDS)==len(result) else None

def process(path,profile,tenant='SYN-TENANT',ledger=None,approved_mapping=None):
 require(profile in PROFILES,'UNKNOWN_PROFILE'); require(tenant=='SYN-TENANT','SYNTHETIC_ONLY'); rows,sha=read_rows(path); mapping=suggest_mapping(rows[0]); require(mapping is not None,'MAPPING_NOT_APPROVED'); require(rows[0]==PROFILES[profile][0] or approved_mapping==mapping,'MAPPING_NOT_APPROVED'); ledger={} if ledger is None else ledger; valid=[]; issues=[]; dup=0
 for index,row in enumerate(rows[1:],2):
  try:
   require(len(row)==len(FIELDS),'ROW_WIDTH'); d=normalize([row[mapping[f]] for f in FIELDS],profile); key=(tenant,profile,d['id']); prior=ledger.get(key)
   if prior:
    require(prior==d,'CONFLICTING_ID'); dup+=1; continue
   if d['kind']=='REFUND':
    original=ledger.get((tenant,profile,d['original'])); require(original and original['kind']=='SALE' and original['customer']==d['customer'] and original['date']<=d['date'],'ORPHAN_REFUND')
    prev=[v for k,v in ledger.items() if k[:2]==key[:2] and v['kind']=='REFUND' and v['original']==d['original']]
    require(all(sum(v[f] for v in prev)+d[f]<=original[f] for f in ('gross','discount','net','cogs')),'EXCESS_REFUND')
   ledger[key]=d.copy(); valid.append(dict(d,source=profile,row=index,file_sha256=sha,source_id=str(uuid5(NAMESPACE_URL,':'.join(key))),currency='TOMAN',source_currency=PROFILES[profile][1],mapping_version='2.0',classification='SYNTHETIC'))
  except (ValueError,TypeError) as e: issues.append({'source':profile,'row':index,'reason':str(e)})
 totals={k:sum((1 if r['kind']=='SALE' else -1)*r[k] for r in valid) for k in ('gross','discount','net','cogs')}; totals['profit']=totals['net']-totals['cogs']
 receipt=dict(source=profile,file=Path(path).name,sha256=sha,rows=len(rows)-1,validated=len(valid),duplicates=dup,quarantined=len(issues),totals=totals,status='QUARANTINED' if issues else 'PREVIEW_ONLY',coverage_verified=False,committed=False)
 return valid,issues,receipt
if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('file');p.add_argument('profile',choices=PROFILES); a=p.parse_args(); print(json.dumps(process(a.file,a.profile)[2],indent=2))
