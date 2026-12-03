# Checks for the none_reason: product witness for n=111, excess statistics.
import itertools, sys
from data import A, EXTRA
r3 = dict(map(int, l.split()) for l in open('r3.txt'))
def free(S, n):
    S = sorted(set(x % n for x in S)); T = set(S)
    for x in S:
        for z in S:
            if x == z: continue
            # y with 2y = x+z mod n
            for y in range(n):
                if (2*y - x - z) % n == 0 and y in T: return False
    # x, y, x with 2y=2x, y != x (even n)
    for x in S:
        for y in S:
            if y != x and (2*y - 2*x) % n == 0: return False
    return True
def best(n, target):
    # find a 3AP-free set of size target in Z_n containing 0 (simple DFS)
    sol = []
    def dfs(start, cur):
        if len(cur) == target: sol.append(list(cur)); return True
        for v in range(start, n):
            if n - v < target - len(cur): return False
            if free(cur + [v], n):
                cur.append(v)
                if dfs(v+1, cur): return True
                cur.pop()
        return False
    dfs(1, [0]); return sol[0] if sol else None
W37 = best(37, 10); print('witness 37:', W37, free(W37, 37))
W111 = [a + 37*b for a in W37 for b in (0, 1)]
print('product set in Z_111, size', len(W111), 'free:', free(W111, 111), ' r3(56)=', r3[56])
ex = {n: A[n] - r3[(n+1)//2] for n in range(3, 101)}
print('excess>0 n<=79:', [n for n in range(3,80) if ex[n] > 0])
print('excess>0 80..100:', [n for n in range(80,101) if ex[n] > 0])
print('max excess', max(ex.values()), [n for n in ex if ex[n]==max(ex.values())])
print('extra 101..112 excess:', {n: EXTRA[n]-r3[(n+1)//2] for n in EXTRA})
print('ratio max n>=40:', max((A[n]/r3[(n+1)//2], n) for n in range(40,101)))
print('3^k:', [(3**k, A[3**k], r3[(3**k+1)//2]) for k in range(1,5)])
