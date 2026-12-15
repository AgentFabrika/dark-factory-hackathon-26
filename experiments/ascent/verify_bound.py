"""Compare the compiled certificate to exhaustive enumeration on small generated cases."""
import random,itertools,subprocess
def check(seed):
    rng=random.Random(seed)
    D=4
    cap=[rng.randint(0,2) for _ in range(D)]
    lines=['4 3',' '.join(map(str,cap))]
    candidates=[]
    for j in range(3):
        path=[];lines.append('4')
        for t in range(D):
            row=[rng.randint(0,5000) for _ in range(min(3,t+2))]
            window=rng.randint(0,1)
            path.append((window,row))
            lines.append(f'{t} {window} {len(row)} '+' '.join(map(str,row)))
        opts=[]
        for seq in itertools.combinations_with_replacement(range(3),D):
            used=[int(a!=b) for a,b in zip((0,*seq),seq)]
            if all(v<len(costs) and u<=win for (win,costs),v,u in zip(path,seq,used)):
                opts.append((used,sum(costs[v] for (_,costs),v in zip(path,seq))))
        candidates.append(opts)
    exact=min(sum(z[1] for z in combo) for combo in itertools.product(*candidates) if all(sum(z[0][t] for z in combo)<=cap[t] for t in range(D)))
    z,b=map(int,subprocess.check_output(['./bound'],text=True,input='\n'.join(lines)+'\n').split())
    assert 0<=z<=b<=exact,(seed,z,b,exact)
if __name__=='__main__':
    for i in range(150):check(i)
    print('150/150')
