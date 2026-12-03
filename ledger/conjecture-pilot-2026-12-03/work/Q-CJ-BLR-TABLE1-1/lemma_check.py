"""Check the lemma w*(3;r) <= M(3,2r-1) on the project's witnesses: a good r-colouring c of [1,N] gives the one-per-block
set x_i = (i-1)(2r-1) + c(i) - 1 (blocks of length 2r-1), which must be 3-AP-free. Also re-verify the colourings."""
import sys
def good(c):
    n=len(c); return all(c[a]+c[a+2*d]!=2*c[a+d] for a in range(n) for d in range(1,(n-1-a)//2+1))
def apfree(xs):
    S=set(xs); xs=sorted(xs)
    return not any((2*xs[j]-xs[i]) in S for i in range(len(xs)) for j in range(i+1,len(xs)))
for path,r in [("../../../../answer/witness/wstar_r5_n75.txt",5),("../../../../answer/witness/wstar_r6_n82.txt",6)]:
    s="".join(ch for ch in open(path).read() if ch.isdigit()); c=[int(ch) for ch in s]
    L=2*r-1; xs=[i*L+c[i]-1 for i in range(len(c))]
    blocks_ok=all(i*L<=xs[i]<=(i+1)*L-1 for i in range(len(c)))
    print(path.split('/')[-1], "N=",len(c), "max colour",max(c), "good colouring:",good(c), "M-set blocks ok:",blocks_ok, "3-AP-free:",apfree(xs), f"=> M(3,{L}) >= {len(c)+1}")
