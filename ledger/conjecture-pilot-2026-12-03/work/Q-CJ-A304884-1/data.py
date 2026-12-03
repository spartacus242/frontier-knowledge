# A304884 a(1..79) from OEIS (page read 2026-12-03); a(80..100) from research/problems/cyclic-3ap/claims/2026-11-25-1/terms.csv
OEIS = [1,2,2,2,2,2,3,3,4,4,4,4,4,4,4,4,5,5,6,5,6,6,6,6,7,7,8,8,8,8,8,8,8,8,9,8,10,8,10,9,9,9,9,9,10,10,10,10,10,10,11,12,11,11,11,11,12,11,12,12,13,12,13,13,14,13,13,13,14,14,14,14,14,14,14,14,14,14,15]
NEW = [15,16,16,16,16,17,16,16,16,16,16,17,16,17,16,17,17,17,16,17,17]
A = {i+1: v for i, v in enumerate(OEIS + NEW)}
A[2] = 1  # by the frozen definition (OEIS lists 2)
EXTRA = dict(zip(range(101,113), [17,17,18,17,18,17,18,18,18,19,20,18]))  # single-program, not cross-checked
