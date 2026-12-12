"""Build backend/data/pincodes_in.tsv.gz from GeoNames (CC BY 4.0): one row per post-office place.
Columns: pincode, place, district, state, lat, lng, main (1 = the name shown for the PIN code)."""
import csv, collections, gzip, math, re, sys
src, out = sys.argv[1], sys.argv[2]
rows=[r for r in csv.reader(open(src+'/IN.txt',encoding='utf-8'),delimiter='\t')]
norm=lambda s: re.sub(r'[^a-z]','',s.lower())
pop=collections.defaultdict(list)
for r in csv.reader(open(src+'/cities500.txt',encoding='utf-8'),delimiter='\t'):
    if r[8]!='IN': continue
    names={r[1],r[2]}|set(r[3].split(',')) if r[3] else {r[1],r[2]}
    for n in names:
        if n: pop[norm(n)].append((int(r[14] or 0),float(r[4]),float(r[5])))
def km(a,b,c,d): return math.hypot((a-c)*111,(b-d)*111*math.cos(math.radians(a)))
def clean(n):
    n=re.sub(r'\s*\((?:[^)]*)\)\s*$','',n).strip()          # "Lalbagh (Lucknow)" -> "Lalbagh"
    n=re.sub(r'\s+(G\.?P\.?O\.?|H\.?O\.?|S\.?O\.?|B\.?O\.?)$','',n,flags=re.I).strip()
    return n
by=collections.defaultdict(list)
for r in rows: by[r[1]].append(r)
outrows=[]; stats=collections.Counter()
for pin,rs in by.items():
    acc4=[r for r in rs if r[11]=='4'] or rs
    lat=sum(float(r[9]) for r in acc4)/len(acc4); lng=sum(float(r[10]) for r in acc4)/len(acc4)
    # 1) a G.P.O. names the city; 2) a precisely placed post office that is a populated place (largest wins);
    # 3) the shortest precisely placed name; 4) the shortest name.
    main=next((r for r in rs if re.search(r'G\.?P\.?O',r[2])),None)
    if main: stats['gpo']+=1
    if main is None:
        best=None
        for r in [r for r in rs if r[11]=='4']:
            for p,clat,clng in pop.get(norm(clean(r[2])),[]):
                if km(float(r[9]),float(r[10]),clat,clng)<10 and (best is None or p>best[0]): best=(p,r)
        if best: main=best[1]; stats['population']+=1
    if main is None:  # a town of 50,000+ people within 10 km of the PIN code's centre
        best=None
        for r in rs:
            for p,clat,clng in pop.get(norm(clean(r[2])),[]):
                if p>=50000 and km(lat,lng,clat,clng)<10 and (best is None or p>best[0]): best=(p,r)
        if best: main=best[1]; stats['town']+=1
    if main is None:
        pool=[r for r in rs if r[11]=='4'] or rs
        main=sorted(pool,key=lambda r:(len(clean(r[2])),r[2]))[0]; stats['shortest']+=1
    seen=set()
    for r in rs:
        name=clean(r[2])
        if not name or name.lower() in seen: continue
        seen.add(name.lower())
        outrows.append((pin,name,r[5] or r[3],r[3],r[9],r[10],'1' if r is main else '0'))
    if main is not None and clean(main[2]).lower() not in seen: pass
print(stats, 'places', len(outrows))
with gzip.open(out,'wt',encoding='utf-8',newline='') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n'); w.writerow(['pincode','place','district','state','lat','lng','main']); w.writerows(outrows)
show={'110030','110001','560001','600001','226001','800001','110016','400001','302001','823001','845401'}
for r in outrows:
    if r[0] in show and r[6]=='1': print(r)
