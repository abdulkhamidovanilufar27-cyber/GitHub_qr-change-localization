
"""All numbers of the article. Dev documents set the thresholds, unseen documents give the results."""
import os,sys,json,time,difflib,numpy as np,pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import evaluate as E,payload as PL
C=sys.argv[1]; L=E.lib(C+"/v2"); out={}
rd=lambda f:[json.loads(l) for l in open(C+"/"+f)]
sets={"short":(rd("ocr_100.jsonl"),rd("ocr_200.jsonl"),[400,560,800,1100],50,["past","orta","kuchli"]),}
lg=rd("ocr_long.jsonl"); sets["long"]=([r for r in lg if r["doc"]<1040],[r for r in lg if r["doc"]>=1040],[1700,2200,3300,4400],30,["past","orta"])
RULE={"Teng":("uniform",1),"Optimal":("opt",1)}; W=E.DAMAGE; rg=np.random.default_rng(1)
def wer(p): return sum(max(b-a,d-c) for k,a,b,c,d in difflib.SequenceMatcher(None,p["R0"],p["raw"],autojunk=False).get_opcodes() if k!="equal")/len(p["R0"])
frames=[]
for nm,(dv,te,BUD,nk,levs) in sets.items():
    m={k+" + qoida":v for k,v in RULE.items()}
    if nm=="short": m.update({"Teng, qoidasiz":("uniform",0),"Optimal, qoidasiz":("opt",0)})
    TH=E.thresholds(E.evaluate(dv,L,BUD,nk,meth=m)); N=E.apply(E.evaluate(te,L,BUD,nk,meth=m),TH); N["set"]=nm; frames.append(N)
    out[nm+"_tau2200" if nm=="long" else nm+"_tau"]={l:TH[("Optimal + qoida",l,2200 if nm=="long" else 400)] for l in levs}
    i0=[r for r in te if not r["tam"] and r["lev"]=="past"]; P0=[E.prep(r) for r in i0]
    print("==",nm,"dev",len({r["doc"] for r in dv}),"test",len(i0),"words med/min/max",np.median([len(p["R"]) for p in P0]),min(len(p["R"]) for p in P0),max(len(p["R"]) for p in P0),"protected share",np.mean([np.mean([c!="body" for _,c in p["R"]]) for p in P0]).round(3))
    for l in levs:
        X=[r for r in te if r["lev"]==l]; print(l,"QR",np.mean([r["qr"] for r in X]),"WER",np.mean([wer(E.prep(r,False)) for r in X if not r["tam"]]).round(4))
    for t,col in ((0,"alarm"),(1,"alarm"),(1,"loc")):
        print("tam",t,col); print(N[N.tam==t].pivot_table(index=["lev","meth"],columns="B",values=col).mul(100).round(1).to_string())
    print("by class");print(N[(N.tam==1)&N.B.isin(BUD[:3])&N.meth.str.contains("[+] q")].pivot_table(index=["lev","B","meth"],columns="att",values="alarm").mul(100).round(1).to_string())
    X=N[(N.tam==1)&N.meth.str.contains("[+] q")]
    for l in levs:
        for B in BUD:
            p=X[(X.lev==l)&(X.B==B)].pivot(index="doc",columns="meth",values="alarm"); d=(p["Optimal + qoida"]-p["Teng + qoida"]).values; n=len(d)
            w=X[(X.lev==l)&(X.B==B)].drop_duplicates("doc").set_index("doc").loc[p.index].att.map(W).values; I=rg.integers(0,n,(10000,n)); b=d[I].mean(1); bw=(d[I]*w[I]).sum(1)/w[I].sum(1)
            print(l,B,"diff %.1f [%.1f; %.1f] weighted %.1f [%.1f; %.1f]"%tuple(100*v for v in (d.mean(),*np.quantile(b,[.025,.975]),(d*w).sum()/w.sum(),*np.quantile(bw,[.025,.975]))))
    # theory: 1-2^-b of the altered word, good scan
    for B in BUD:
        for k in ("uniform","opt"):
            v=[1-2.0**-E.alloc(E.prep(r)["R"],B,k)[E.prep(r)["pos"]] for r in te if r["tam"] and r["lev"]=="past"]; print("theory",B,k,round(100*np.mean(v),1),end="; ")
    print()
    if nm=="long":
        # sensitivity to the damage weights
        for nmw,dm in {"all equal":dict(amount=1,date=1,name=1,number=1,body=1),"strong":dict(amount=10,date=5,name=5,number=5,body=1)}.items():
            mm={"Optimal + qoida":("opt",1)}; t2=E.thresholds(E.evaluate(dv,L,[2200],20,dm,mm)); s=E.apply(E.evaluate(te,L,[2200],20,dm,mm),t2)
            print("weights",nmw,s[s.B==2200].groupby(["lev","tam"]).alarm.mean().mul(100).round(1).to_dict())
        ta=out["long_tau2200"]; res=[]; 
        for r in te:
            t0=time.time(); q=PL.verify(bytes.fromhex(r["pay"]),r["o1"],r["o2"],2200,b"demo-key-for-the-experiment-only",ta[r["lev"]]) if r["pay"] else None; dt=time.time()-t0
            pos=E.ref_tokens(r["ref"])[1].get(r["pos"],-9); res.append((r["lev"],r["tam"],bool(q and q[1]),bool(q and any(abs(f[0]-pos)<=1 for f in q[1])),dt,q is None))
        R=pd.DataFrame(res,columns=["lev","tam","alarm","loc","t","fail"]); print("END-TO-END");print(R.groupby(["lev","tam"]).agg(alarm=("alarm","mean"),loc=("loc","mean"),t=("t","mean"),fail=("fail","sum"),n=("t","size")).round(3).to_string())
        t0=time.time(); [PL.build(r["ref"],2200,b"k",1) for r in i0]; print("build s/doc",(time.time()-t0)/len(i0),"payload bytes",{r["npay"] for r in i0},"ver",{r["ver"] for r in i0},"pages",pd.Series([r["pages"] for r in i0]).value_counts().to_dict())
pd.concat(frames).to_csv(C+"/final.csv",index=False); json.dump(out,open(C+"/final_tau.json","w"))
