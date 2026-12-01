"""Break-year Jalali civil calendar, supported years 1200..1499."""
from datetime import date, timedelta

BREAKS=(-61,9,38,199,426,686,756,818,1111,1181,1210,1635,2060,2097,2192,2262,2324,2394,2456,3178)

def trunc(a,b):
    return (abs(a)//b)*(-1 if a<0 else 1)

def mod(a,b):
    return a-trunc(a,b)*b

def new_year(y):
    if not 1200<=y<=1500: raise ValueError('JALALI_YEAR_RANGE')
    gy=y+621; leap=-14; jp=BREAKS[0]
    for jm in BREAKS[1:]:
        jump=jm-jp
        if y<jm: break
        leap+=trunc(jump,33)*8+trunc(mod(jump,33),4)
        jp=jm
    n=y-jp
    leap+=trunc(n,33)*8+trunc(mod(n,33)+3,4)
    if mod(jump,33)==4 and jump-n==4: leap+=1
    g_leap=trunc(gy,4)-trunc((trunc(gy,100)+1)*3,4)-150
    return date(gy,3,20+leap-g_leap)

def jalali_date(y,m,d):
    if not 1200<=y<=1499 or not 1<=m<=12: raise ValueError('INVALID_JALALI_DATE')
    start=new_year(y); length=(new_year(y+1)-start).days
    maxday=31 if m<=6 else 30 if m<=11 else length-336
    if not 1<=d<=maxday: raise ValueError('INVALID_JALALI_DATE')
    return start+timedelta(days=(m-1)*31 if m<=7 else 186+(m-7)*30)+timedelta(days=d-1)
