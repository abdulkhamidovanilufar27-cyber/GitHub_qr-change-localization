
"""QR payload: id(8) | n(12) R(8) | R*(gap10,len3,class2) | control bits | HMAC-SHA-256 truncated to 16 bytes."""
import hmac,hashlib,evaluate as E
CL=["amount","date","name","number"]
def fw(key,i,s,b):
    if b==0: return 0
    return int.from_bytes(hmac.new(key,i.to_bytes(2,"big")+s.encode(),hashlib.sha256).digest()[:8],"big")>>(64-b)
def runs(cls):
    R=[];i=0;last=0
    while i<len(cls):
        if cls[i]=="body": i+=1; continue
        j=i
        while j<len(cls) and cls[j]==cls[i] and j-i<7: j+=1
        R.append((i-last,j-i,CL.index(cls[i]))); last=j; i=j
    return R
def build(ref,B,key,did):
    R,_=E.ref_tokens(ref); R=[(E.fold(s),c) for s,c in R]; b=E.alloc(R,B,"opt"); rr=runs([c for _,c in R])
    bits=format(len(R),"012b")+format(len(rr),"08b")+"".join(format(g,"010b")+format(l,"03b")+format(c,"02b") for g,l,c in rr)
    bits+="".join(format(fw(key,i,s,int(b[i])),"0%db"%b[i]) for i,(s,_) in enumerate(R))
    bits+="0"*(-len(bits)%8); body=did.to_bytes(8,"big")+int(bits,2).to_bytes(len(bits)//8,"big")
    return body+hmac.new(key,b"doc"+body,hashlib.sha256).digest()[:16]
def parse(p,B,key):
    body,tag=p[:-16],p[-16:]
    if not hmac.compare_digest(tag,hmac.new(key,b"doc"+body,hashlib.sha256).digest()[:16]): return None
    s=bin(int.from_bytes(b"\1"+body[8:],"big"))[3:]; n,r=int(s[:12],2),int(s[12:20],2); k=20; cls=["body"]*n; i=0
    for _ in range(r):
        i+=int(s[k:k+10],2); l=int(s[k+10:k+13],2); c=CL[int(s[k+13:k+15],2)]; k+=15
        for _ in range(l): cls[i]=c; i+=1
    b=E.alloc([("",c) for c in cls],B,"opt"); w=[]
    for x in b: w.append(int(s[k:k+x],2)); k+=int(x)
    return int.from_bytes(body[:8],"big"),cls,b,w

def verify(pay,o1,o2,B,key,tau):
    """End-to-end check of a scan: only the QR payload, the key and the OCR output are used."""
    g=parse(pay,B,key)
    if g is None: return None
    did,cls,b,w=g; P=E.prep(dict(o1=o1,o2=o2,ref=[],pos=-1)); s,alt,conf,ag,num=P["strs"],P["alt"],P["conf"],P["agree"],P["num"]; n,m=len(cls),len(s)
    import functools
    @functools.lru_cache(None)
    def ok(i,t): return bool(t) and fw(key,i,t,int(b[i]))==w[i]
    INF=1e9; D=[[INF]*(m+1) for _ in range(n+1)]; T=[[0]*(m+1) for _ in range(n+1)]; D[0][0]=0
    for i in range(n+1):
        c0=i*m//n
        for j in range(max(0,c0-12),min(m,c0+12)+1):
            if i==0 and j==0: continue
            best,t=INF,0
            if i and D[i-1][j]+5<best: best,t=D[i-1][j]+5,4
            if j and D[i][j-1]+5<best: best,t=D[i][j-1]+5,5
            if i and j:
                I,J=i-1,j-1; q=D[I][J]
                c,tt=(q,1) if ok(I,s[J]) else (q+.7,2) if not ag[J] and ok(I,alt[J]) else (q+4,3)
                if c<best: best,t=c,tt
                if j>1 and D[i-1][j-2]+2<best and ok(I,s[J-1]+s[J]): best,t=D[i-1][j-2]+2,6
                if i>1 and D[i-2][j-1]+2<best and any(ok(I-1,s[J][:k]) and ok(I,s[J][k:]) for k in range(1,len(s[J]))): best,t=D[i-2][j-1]+2,7
            D[i][j],T[i][j]=best,t
    i,j=n,m; F=[]
    while i or j:
        t=T[i][j]; e=0; nu=0; at=i-1; jj=j-1
        if t==3: nu=num[j-1]; e=conf[j-1]/100*(1 if ag[j-1] else .3); i-=1;j-=1
        elif t==4: nu=cls[i-1] in("amount","date","number"); e=.35; i-=1
        elif t==5: nu=num[j-1]; e=conf[j-1]/100*(.6 if ag[j-1] else .2); j-=1
        elif t==6: i-=1;j-=2
        elif t==7: i-=2;j-=1
        elif t==0: break
        else: i-=1;j-=1
        if e>(tau[0] if nu else tau[1]): F.append((at,jj,round(float(e),2)))
    return did,F
