"""Search on 80 training worlds. Monitor 16 separate development worlds."""
import numpy as np,os,subprocess,json,sys
from pathlib import Path
proc=subprocess.Popen(['./rollout','96'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
                      env=dict(os.environ,OMP_NUM_THREADS='6'))
def eval_batch(P,seeds):
    P=np.asarray(P)
    if P.shape[1]==26:P=np.pad(P,((0,0),(0,19)))
    print(len(P),len(seeds),*seeds,*P.flatten(),file=proc.stdin,flush=True)
    return np.fromstring(proc.stdout.readline(),sep=' ').reshape(len(P),len(seeds))
rng=np.random.default_rng(35 if len(sys.argv)==1 else 471)
mean=np.zeros(26 if len(sys.argv)==1 else 45);mean[0]=1
initial=eval_batch([mean],range(96))[0]
archive=[]
if len(sys.argv)>1:mean[:26]=json.loads(Path('history.json').read_text())[-1]['params']
for gen in range(65):
    ids=rng.choice(80,18,replace=False)
    sigma=.16*(.025/.16)**(gen/64)
    steps=rng.normal(size=(18,len(mean)));steps[:,0]=0
    pop=mean+sigma*np.vstack([steps,-steps])
    values=eval_batch(pop,ids)
    ranks=np.argsort(np.mean(values/initial[ids],axis=1))
    mean=.20*mean+.8*np.average(pop[ranks[:8]],weights=range(8,0,-1),axis=0)
    if gen%4==0:
        report=eval_batch([mean],range(96))[0]/initial
        archive.append(dict(gen=gen,params=mean.tolist(),train=report[:80].mean(),dev=report[80:].mean()))
        print(gen,archive[-1]['train'],archive[-1]['dev'],flush=True)
        Path('history.json' if len(sys.argv)==1 else 'expanded.json').write_text(json.dumps(archive,indent=2))
proc.stdin.close()
assert proc.wait()==0
