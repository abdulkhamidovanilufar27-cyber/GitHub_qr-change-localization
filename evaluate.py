
import os,re,json,hashlib,ctypes,subprocess,heapq,numpy as np,pandas as pd
H=os.path.dirname(os.path.abspath(__file__))
def lib(tmp):
    so=tmp+"/verify.so"; subprocess.run(["gcc","-O3","-march=native","-shared","-fPIC","-o",so,H+"/verify.c"],check=True); return ctypes.CDLL(so)
LAT=str.maketrans("aceopxyktmhbё","асеорхуктмнве")
def norm(w):
    w=w.lower().translate(LAT); w=re.sub(r"[^0-9a-zа-я]+$|^[^0-9a-zа-я]+","",w); return "" if w in("ne","nе","мо","no") else w
def hid(s): return int.from_bytes(hashlib.blake2b(s.encode(),digest_size=8).digest(),"little")|1 if s else 0
FOLD=str.maketrans({"й":"н","и":"н","п":"н","я":"в","е":"о","а":"о","с":"о","э":"о","щ":"ш","ц":"ш","ы":"ь","ъ":"ь","г":"т"})
def fold(s,on=True):
    """OCR-invariant skeleton: look-alike letters share one symbol; digits are never folded."""
    if not on: return s
    return s if re.search(r"\d",s) else re.sub(r"[^a-zа-я]","",s).replace("ю","но").replace("кн","но").translate(FOLD)
CONF={}
for a,b in "ин нп пи ес со ео шщ цщ лп ьы вз тг ао кн ми ую бв жк зэ".split(): CONF.setdefault(a,[]).append(b); CONF.setdefault(b,[]).append(a)
def ref_tokens(ref):
    R=[];mp={}
    for i,(w,c,p) in enumerate(ref):
        s=norm(w.replace(" ","") if c=="amount" else w)
        if s: mp[i]=len(R); R.append((s,c))
    return R,mp
def ocr_tokens(o):
    L=[]
    for t,c,x,y,w,h in o:
        s=norm(t)
        if not s: continue
        raw=t.strip(".,;:")
        if L and re.fullmatch(r"\d{3}",raw) and re.fullmatch(r"\d{1,3}( \d{3})*",L[-1][6]) and abs(y+h/2-L[-1][3]-L[-1][5]/2)<h and x-(L[-1][2]+L[-1][4])<25:
            q=L[-1]; L[-1]=[q[0]+s,min(c,q[1]),q[2],min(y,q[3]),x+w-q[2],max(h,q[5]),q[6]+" "+raw]; continue
        L.append([s,c,x,y,w,h,raw])
    return L
def prep(r,f=True):
    a,b=ocr_tokens(r["o1"]),ocr_tokens(r["o2"])
    if np.mean([x[1] for x in b] or [0])>np.mean([x[1] for x in a] or [0]): a,b=b,a
    m=len(a); s=[fold(x[0],f) for x in a]; alt=[]
    for x in a:
        z=[y for y in b if x[2]-4<=y[2]+y[4]/2<=x[2]+x[4]+4 and abs(y[3]+y[5]/2-x[3]-x[5]/2)<.6*max(x[5],12)]
        alt.append(fold("".join(y[0] for y in sorted(z,key=lambda y:y[2])),f))
    c0=[0];cs=[];s0=[0];sa=[];sb=[]
    for t in s:
        if re.fullmatch(r"[а-я]{4,}",t):
            for k,ch in enumerate(t): cs+=[hid(t[:k]+u+t[k+1:]) for u in CONF.get(ch,[])]
        for k in range(1,len(t)): sa.append(hid(t[:k]));sb.append(hid(t[k:]))
        c0.append(len(cs));s0.append(len(sa))
    U=lambda v:np.array(v or [0],np.uint64); I=lambda v:np.array(v,np.int32)
    R,mp=ref_tokens(r["ref"]); raw=[x[0] for x in a]; R0=[q for q,_ in R]; R=[(fold(q,f),c) for q,c in R]
    return dict(alt=alt,raw=raw,R0=R0,num=I([int(bool(re.search(r"\d",t))) for t in s]),R=R,pos=mp.get(r["pos"],-1),strs=s,m=m,id=U([hid(t) for t in s]),id2=U([hid(t) for t in alt]),mrg=U([0]+[hid(s[k-1]+s[k]) for k in range(1,m)]),
      conf=np.array([x[1] for x in a],np.float32),agree=I([int(p==q) for p,q in zip(s,alt)]),c0=I(c0),cs=U(cs),s0=I(s0),sa=U(sa),sb=U(sb))
MAPBITS=15   # one run of protected words: gap 10 bits, length 3 bits, class 2 bits
DAMAGE=dict(amount=5,date=4,name=4,number=3,body=1)
def alloc(R,B,kind,damage=DAMAGE,maxb=24):
    n=len(R)
    if kind=="uniform":
        q,e=divmod(B,n); return np.array([q+(i<e) for i in range(n)],np.int32)
    runs=sum(c!="body" and (i==0 or R[i-1][1]!=c) for i,(s,c) in enumerate(R)); B-=MAPBITS*runs   # class map kept inside the same budget
    cnt=pd.Series([c for _,c in R]).value_counts(); w=[damage[c]/cnt[c] for _,c in R]
    b=np.ones(n,np.int32); left=B-n; assert left>=0
    h=[(-w[i]/2,i) for i in range(n)]; heapq.heapify(h)
    while left and h:
        g,i=heapq.heappop(h); b[i]+=1; left-=1
        if b[i]<maxb: heapq.heappush(h,(g/2,i))
    return b
def run(L,P,b,rule,cls_known,nkey,seed):
    ref=np.array([hid(s) for s,_ in P["R"]],np.uint64); n=len(ref); p=lambda a:a.ctypes.data_as(ctypes.c_void_p)
    al=np.zeros(n,np.int32)     # look-alikes are handled by folding, no candidate search
    ni=np.array([int(cls_known and c in("amount","date","number")) for _,c in P["R"]],np.int32)
    o=[np.zeros(nkey,np.float32),np.zeros(nkey,np.int32),np.zeros(nkey,np.float32),np.zeros(nkey,np.int32)]
    L.verify(n,p(ref),p(b),p(al),P["m"],*[p(P[k]) for k in("id","id2","mrg","conf","agree","c0","cs","s0","sa","sb","num")],p(ni),int(rule),nkey,ctypes.c_uint64(seed),*map(p,o)); return o
METH={"Teng, qoidasiz":("uniform",0),"Teng + qoida":("uniform",1),"Optimal, qoidasiz":("opt",0),"Optimal + qoida":("opt",1)}
def evaluate(rows,L,budgets,nkey=50,damage=DAMAGE,meth=METH):
    out=[]
    for r in rows:
        Q={0:prep(r,False),1:prep(r,True)}; base=dict(doc=r["doc"],tam=r["tam"],lev=r["lev"],att=r["att"]); z=np.zeros(nkey,np.float32)
        out.append(dict(base,B=0,meth="To'liq xesh",s1=z+float(Q[0]["raw"]!=Q[0]["R0"]),s2=z,l1=z>1,l2=z>1))
        out.append(dict(base,B=0,meth="To'liq xesh + alifbo",s1=z+float(Q[1]["strs"]!=[q for q,_ in Q[1]["R"]]),s2=z,l1=z>1,l2=z>1))
        for B in budgets:
            for k,(al,ru) in meth.items():
                P=Q[ru]; a,wa,c,wc=run(L,P,alloc(P["R"],B,al,damage),ru,al=="opt",nkey,r["doc"]*1000+7)
                out.append(dict(base,B=B,meth=k,s1=a,s2=c,l1=np.abs(wa-P["pos"])<=1,l2=np.abs(wc-P["pos"])<=1))
    return pd.DataFrame(out)
def _tau(v,f): return float(next(t for t in np.concatenate([[0],np.unique(v)]) if (v>t).mean()<=f))
def thresholds(E,fpr=.05):
    """Per method, budget, scan level: numeric and word thresholds from INTACT development pages, half of the allowance each."""
    T={}
    for k,g in E[E.tam==0].groupby(["meth","lev","B"]):
        a,b=np.concatenate(g.s1.values),np.concatenate(g.s2.values)
        T[k]=(0.,0.) if k[0].startswith("To'liq") else ((_tau(a,fpr/2),_tau(b,fpr/2)) if "+" in k[0] else (_tau(a,fpr),0.))
    return T
def apply(E,T):
    o=[]
    for _,r in E.iterrows():
        t=T[(r.meth,r.lev,r.B)]; x,y=r.s1>t[0],r.s2>t[1]
        o.append(dict(meth=r.meth,lev=r.lev,B=r.B,doc=r.doc,tam=r.tam,att=r.att,alarm=(x|y).mean(),loc=((x&r.l1)|(y&r.l2)).mean()))
    return pd.DataFrame(o)
