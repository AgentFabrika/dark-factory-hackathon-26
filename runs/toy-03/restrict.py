import subprocess as sp, re, json
for role in ['flow','core','proof','tune']:
    scope=['band','--session','rehearse3-'+role]
    def grants():
        return sp.check_output(scope+['agent','access','show'],text=True)
    args=['--chats','own']
    for k in re.findall('^([a-z_]+): on ',grants(),re.M):
        args.extend(['--grant',k+'=off'])
    sp.run(scope+['agent','access','set',*args],stdout=sp.DEVNULL,check=True)
    g=grants()
    assert ': on ' not in g and 'chat_access: own' in g
    print(role,'own room only, optional grants off')
