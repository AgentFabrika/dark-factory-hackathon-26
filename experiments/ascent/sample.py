import teacher,features,plan,fast
import numpy as np,sys,multiprocessing as mp
def sample(seed):
    prices,labels=teacher.read(seed)
    rows=[]
    def callback(s):
        k,x=features.options(s)
        t=s['day']
        for key,row in zip(k,x):
            y=labels[t].get(key[:3],0)
            rows.append([*row,y,prices[t]])
        return plan.plan_day(s)
    loss=fast.play(seed,callback)
    np.save(f'cache/{seed}.npy',np.array(rows,dtype=np.float32))
    return seed,len(rows),loss
if __name__=='__main__':
    with mp.Pool(7) as pool:
        for row in pool.imap_unordered(sample,range(300101,300101+int(sys.argv[1]))):print(*row,flush=True)
