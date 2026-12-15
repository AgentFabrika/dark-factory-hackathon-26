from experiment import evaluate
if __name__=='__main__':
    evaluate(range(340001,340037),['start','v3','v4','fusion0.12'])
    evaluate([*range(93501,93513),*range(108201,108225)],['v4'])
