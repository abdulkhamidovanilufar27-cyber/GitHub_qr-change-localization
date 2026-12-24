
import os,sys,json,hashlib
os.environ["OMP_THREAD_LIMIT"]="1"
import cv2,zxingcpp; cv2.setNumThreads(1)
from multiprocessing import Pool
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import gen_docs as G
def job(a):
    d,v,l=a
    t=G.make(d); att=G.ATT[d%5]; pos=-1
    x=t
    if v: x,pos=G.tamper(t,d,att)
    pay=hashlib.shake_256(b"%d"%d).digest(200)
    img,ver,y0=G.render(x,pay); s=G.scan(img,l,d*10+v)
    o1,o2=G.two_pass(s,y0-10,G.LEV[l][0])
    q=False
    for z in (2,3,1.5):
        try: q=q or any(r.bytes==pay for r in zxingcpp.read_barcodes(cv2.resize(s,None,fx=z,fy=z,interpolation=3)))
        except ValueError: pass   # reader failed on this scale; try the next one
        if q: break
    return dict(doc=d,tam=v,lev=l,att=att,pos=pos,ref=t,cur=x[pos][0] if v else "",qr=q,ver=ver,o1=o1,o2=o2)
if __name__=="__main__":
    N0,N1,out=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
    J=[(d,v,l) for d in range(N0,N1) for v in (0,1) for l in G.LEV]
    with Pool(2) as p, open(out,"w") as f:
        for r in p.imap(job,J): f.write(json.dumps(r,ensure_ascii=False)+"\n"); f.flush()
