/* r3(m): largest 3AP-free subset of {0..m-1}, incremental by Russian-doll-ish simple DFS */
#include <stdio.h>
#include <stdlib.h>
int m, best, cur[200], r[200];
int in[400];
void dfs(int pos,int cnt){ if(cnt>best)best=cnt; if(pos>=m)return;
  if(cnt + r[m-pos] <= best) return;
  for(int v=pos; v<m; v++){ if(cnt + r[m-v] <= best) return;
    int ok=1; for(int i=0;i<cnt;i++){ int z=2*v-cur[i]; if(z>=0 && z<m && in[z]){} /* z>v not yet chosen */ int w=2*cur[i]-v; (void)w;
      /* check v as top of AP: x=cur[i], mid=(x+v)/2 */ if(((cur[i]+v)&1)==0 && in[(cur[i]+v)/2]){ok=0;break;} }
    if(!ok) continue; in[v]=1; cur[cnt]=v; dfs(v+1,cnt+1); in[v]=0; }
}
int main(int c,char**a){int N=atoi(a[1]); r[0]=0; for(m=1;m<=N;m++){best=r[m-1]; /* shift: compute r on interval size m using r of smaller */ 
  r[m]=r[m-1]+1; dfs(0,0); r[m]=best; printf("%d %d\n",m,best); fflush(stdout);} }
