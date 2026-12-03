from data import A, EXTRA
r3=dict(map(int,l.split()) for l in open('r3.txt'))
def L(n): return r3[(n+1)//2]
def P(n):
    best=0
    for m in range(2,n):
        if n%m==0: best=max(best,A[m]*A[n//m])
    return best
def Dv(n): return max([A[d] for d in range(1,n) if n%d==0]+[0])
for n in range(3,101):
    lb=max(L(n),P(n),Dv(n))
    print(n,A[n],'r3half',L(n),'prod',P(n),'div',Dv(n),'excess',A[n]-lb, 'r3n', r3.get(n,'-'), 'parity', n%2)
