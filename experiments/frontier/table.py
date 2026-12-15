from collections import defaultdict
import statistics as st,sys
raw=lambda v,r:round(100*max(0,(r-v)/r),1)
if __name__=='__main__':
 data=defaultdict(dict)
 for path in sys.argv[1:]:
    for line in open(path):
        seed,name,l=line.split()
        data[name][int(seed)]=int(l)
 for name,r in data.items():
    ids=r.keys()&data['start'].keys()&data['trial2'].keys()
    if not ids:continue
    scores=[raw(r[i],data['start'][i]) for i in ids]
    dif=[raw(r[i],data['start'][i])-raw(data['trial2'][i],data['start'][i]) for i in ids]
    print(name,len(ids),round(st.mean(scores),3),round(st.mean(dif),3),sum(i>0 for i in dif))
