
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint64_t u64;
static inline u64 mx(u64 x){x+=0x9E3779B97F4A7C15ull;x=(x^(x>>30))*0xBF58476D1CE4E5B9ull;x=(x^(x>>27))*0x94D049BB133111EBull;return x^(x>>31);}
static inline int eq(u64 a,u64 b,int i,int bits,u64 key){ if(a==b||bits==0)return 1; if(!a) return 0; u64 k=mx(key^mx(i+1)); return (mx(a^k)>>(64-bits))==(mx(b^k)>>(64-bits)); }
/* a keyed PRF stands in for truncated HMAC. ev[i] = evidence that reference token i was altered */
void verify(int n,const u64*ref,const int*b,const int*allowc2,int m,const u64*id,const u64*id2,const u64*mrg,const float*conf,const int*agree,
  const int*c0,const u64*cs,const int*s0,const u64*sa,const u64*sb,const int*numj,const int*numi,int rule,int nkey,u64 seed,float*score,int*where,float*score2,int*where2){
 int W=m+1; float*D=malloc(sizeof(float)*(n+1)*W); unsigned char*T=malloc((n+1)*W);
 for(int q=0;q<nkey;q++){ u64 key=mx(seed+q);
  for(int i=0;i<=n;i++)for(int j=0;j<=m;j++){ if(!i&&!j){D[0]=0;T[0]=0;continue;} float best=1e9;int t=0;
    int dg=j-(int)((long)i*m/n); if(dg>12||dg<-12){D[i*W+j]=1e9;T[i*W+j]=0;continue;}
    if(i){float c=D[(i-1)*W+j]+5; if(c<best){best=c;t=4;}}
    if(j){float c=D[i*W+j-1]+5; if(c<best){best=c;t=5;}}
    if(i&&j){ float p=D[(i-1)*W+j-1]; int I=i-1,J=j-1,k=0; float c=p+4; int tt=3;
      if(eq(id[J],ref[I],I,b[I],key)){c=p;tt=1;}
      else if(rule){ if(id2[J]&&!agree[J]&&eq(id2[J],ref[I],I,b[I],key)){c=p+.7f;tt=2;}
        else if(allowc2[I]&&conf[J]<90) for(k=c0[J];k<c0[J+1];k++) if(eq(cs[k],ref[I],I,b[I],key)){c=p+1.5f;tt=2;break;} }
      if(c<best){best=c;t=tt;}
      if(rule&&j>1&&mrg[J]&&eq(mrg[J],ref[I],I,b[I],key)){c=D[(i-1)*W+j-2]+2; if(c<best){best=c;t=6;}}
      if(rule&&i>1)for(k=s0[J];k<s0[J+1];k++) if(eq(sa[k],ref[I-1],I-1,b[I-1],key)&&eq(sb[k],ref[I],I,b[I],key)){c=D[(i-2)*W+j-1]+2; if(c<best){best=c;t=7;}break;}
    }
    D[i*W+j]=best;T[i*W+j]=t; }
  int i=n,j=m,cnt=0,wh=-1,wh2=-1; float mxs=0,mx2=0;
  while(i||j){ int t=T[i*W+j]; float e=0; int at=i-1,nu=0;
    if(t==3){nu=numj[j-1];e=conf[j-1]/100*(agree[j-1]?1:.3f);i--;j--;cnt++;}
    else if(t==4){nu=numi[i-1];e=.35f;i--;cnt++;} else if(t==5){nu=numj[j-1];e=conf[j-1]/100*(agree[j-1]?.6f:.2f);j--;cnt++;}
    else if(t==6){i--;j-=2;} else if(t==7){i-=2;j--;} else if(t==0) break; else {i--;j--;}
    if(nu){if(e>mxs){mxs=e;wh=at;}} else if(e>mx2){mx2=e;wh2=at;} }
  if(!rule){ if(mx2>mxs) wh=wh2; mxs=cnt; mx2=0; wh2=-1;} score[q]=mxs; where[q]=wh; score2[q]=mx2; where2[q]=wh2; }
 free(D);free(T);}
