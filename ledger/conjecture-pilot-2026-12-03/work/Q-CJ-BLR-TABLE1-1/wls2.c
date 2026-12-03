/* Min-conflicts tabu local search for w*(3;r) lower bounds: colourings c:[0,n) -> [0,r) such that no 3-AP x,x+d,x+2d
   has c(x)+c(x+2d) = 2c(x+d) (includes monochromatic). Incremental table conf[i][c] = number of bad APs containing i if
   i had colour c. Usage: wls2 r n seed maxsteps  -> prints FOUND <colouring> or FAIL best=<k>. Independent of the
   project's wls.c (written for this pilot unit). */
#include <stdio.h>
#include <stdlib.h>
#define MX 256
static int r, n, col[MX], conf[MX][8]; static long long tabu[MX][8];
static unsigned long long rs = 88172645463325252ULL;
static unsigned rnd(void){ rs ^= rs<<13; rs ^= rs>>7; rs ^= rs<<17; return (unsigned)(rs>>11); }
/* for AP (p,q,t) with roles: the colour position 'who' would need to be bad, given others */
static void touch(int a, int b, int c, int sgn){ /* a<b<c an AP; update conf for each position given other two */
  int t;
  t = 2*col[b]-col[c]; if (t>=0 && t<r) conf[a][t]+=sgn;      /* a bad if col[a]+col[c]=2col[b] */
  t = col[a]+col[c]; if ((t&1)==0){ t>>=1; conf[b][t]+=sgn; }  /* b bad */
  t = 2*col[b]-col[a]; if (t>=0 && t<r) conf[c][t]+=sgn;
}
static void forall_aps_with(int i, int sgn){ /* touch every AP containing i, but only the parts for the OTHER positions matter; we recompute fully */
  for (int d=1; i+2*d<n; d++) touch(i,i+d,i+2*d,sgn);
  for (int d=1; i-2*d>=0; d++) touch(i-2*d,i-d,i,sgn);
  for (int d=1; i-d>=0 && i+d<n; d++) touch(i-d,i,i+d,sgn);
}
int main(int argc,char**argv){
  r=atoi(argv[1]); n=atoi(argv[2]); rs ^= (unsigned long long)atoll(argv[3])*0x9E3779B97F4A7C15ULL; long long maxs=atoll(argv[4]);
  for(int k=0;k<20;k++) rnd();
  for(int i=0;i<n;i++) col[i]=rnd()%r;
  for(int a=0;a<n;a++) for(int d=1;a+2*d<n;d++) touch(a,a+d,a+2*d,1);
  /* note: conf[i][c] counts APs where i is bad as function of others; for i's own entries touch() with i's current colour
     is irrelevant since entries for i depend only on the other two. */
  int cur=0; for(int i=0;i<n;i++) cur+=conf[i][col[i]]; cur/=3; int best=cur;
  for(long long step=0; step<maxs && cur>0; step++){
    /* candidate positions: those in conflict */
    int bi=-1,bc=-1,bd=1<<30,cnt=0;
    for(int i=0;i<n;i++){ if(conf[i][col[i]]==0) continue;
      for(int c=0;c<r;c++){ if(c==col[i]) continue; int delta=conf[i][c]-conf[i][col[i]];
        if(tabu[i][c]>step && cur+delta>=best) continue;
        if(delta<bd){bd=delta;bi=i;bc=c;cnt=1;} else if(delta==bd && rnd()%(++cnt)==0){bi=i;bc=c;} } }
    if(bi<0 || (rnd()%100)<2){ bi=rnd()%n; bc=rnd()%r; if(bc==col[bi]) bc=(bc+1)%r; bd=conf[bi][bc]-conf[bi][col[bi]]; }
    forall_aps_with(bi,-1); tabu[bi][col[bi]]=step+7+rnd()%10; col[bi]=bc; forall_aps_with(bi,1);
    cur+=bd; if(cur<best) best=cur;
  }
  /* verify */
  int bad=0; for(int a=0;a<n;a++) for(int d=1;a+2*d<n;d++) if(col[a]+col[a+2*d]==2*col[a+d]) bad++;
  if(bad==0){ printf("FOUND n=%d r=%d ",n,r); for(int i=0;i<n;i++) printf("%d",col[i]+1); printf("\n"); }
  else printf("FAIL n=%d r=%d best=%d\n",n,r,best);
  return 0; }
