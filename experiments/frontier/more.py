from opt import run,train,variant
modes={f'd{d}p{c}':variant(discount=d,cut=c) for d in (.35,.65,.85,.96,.999) for c in (0,-.35,-.65)}
modes.update({f'd85x{i}':variant(discount=.85,**kw) for i,kw in enumerate([dict(weekend=.55),dict(weekend=.15),dict(weekend=2),dict(w=0),dict(late=1),dict(h=4),dict(h=10),dict(b=.8),dict(busy=.6)])})
if __name__=='__main__':run(train,modes)
