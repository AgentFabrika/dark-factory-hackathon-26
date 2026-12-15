"""Diagnostic only. Contains future information. Never part of the service."""
import features,fast,bound,sys,multiprocessing as mp
def run(seed):
    price,labels=bound.bound(seed,100)
    def oracle(s):
        k,x=features.options(s)
        scores=[labels[s['day']].get(key[:3],0) for key in k]
        return features.pick(k,scores,s['slots'])
    return seed,'clairvoyant',fast.play(seed,oracle),price
if __name__=='__main__':
    start,n=map(int,sys.argv[1:])
    with mp.Pool(6) as pool:
        for i,k,l,p in pool.imap(run,range(start,start+n)):
            print(i,k,l,flush=True)
