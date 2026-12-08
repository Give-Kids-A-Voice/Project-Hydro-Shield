import pickle,numpy as np,torch,pcnn
gbm=pickle.load(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'model','gbm.pkl'),'rb')); nets=[]
for k in range(3):
    m=pcnn.Net(); m.load_state_dict(torch.load(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'model',f'cnn{k}.pt'))); m.eval(); nets.append(m)
def score(F,P):
    X=pcnn.prep(P); return 0.5*gbm.predict_proba(F)[:,1]+0.5*np.mean([pcnn.predict(m,X) for m in nets],0)
