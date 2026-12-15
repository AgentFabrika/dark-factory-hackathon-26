import race
for w in [0,.06,.12]:
 for crowd in [.5,1.3,3.]:
    for late in [1,1.7]:
        race.configs[f'w{w}c{crowd}l{late}']=dict(mode='base',w=w,crowd=crowd,late=late)
if __name__=='__main__':
 race.main([701,702,703,24617,24618,24619,73001,73002,73003,73004,73005,73006],list(race.configs)[-18:])
