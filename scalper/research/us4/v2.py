"""variant 2 = trees with market facts, pool of the 300 most traded, picks from the top 100. Average of 3 seeds"""
import sys; sys.path[:0]=["work/r4/final"]; from trees2 import *
import os
SEEDS=(1,2,3); PRM=dict(objective="regression",learning_rate=.03,num_leaves=31,min_data_in_leaf=1000,lambda_l2=100.,feature_fraction=.4,bagging_fraction=.5,bagging_freq=1,num_threads=2,verbose=-1,max_bin=63)
def scores(root,models=None):
    z=prepare(root,300); M=market(z)
    if models is None: s=np.mean([tree_scores(z,raw=M,seed=q) for q in SEEDS],0)
    else:
        B=[lgb.Booster(model_file=m) for m in models]; s=np.full(z["pool"].shape,np.nan); X=np.concatenate([z["X"],M],-1).astype(np.float32)
        for d in np.nonzero(z["full"])[0]:
            i=np.nonzero(z["pool"][d])[0]
            if len(i): s[d,i]=np.mean([m.predict(X[d,i],num_threads=1) for m in B],0)
    return z,np.where(z["rk"]<=100,s,np.nan)
def fit_last():
    z=prepare("data/xs",300); X=np.concatenate([z["X"],market(z)],-1); g=z["pool"]&z["full"][:,None]&np.isfinite(z["r_close"])&np.isfinite(z["vol"]); Y=np.where(g,z["r_close"],np.nan); Y=np.clip(Y-np.nanmean(Y,1,keepdims=True),-.08,.08); g[:len(X)-756]=False; w=1/np.maximum(z["vol"][g],.005)
    for q in SEEDS: lgb.train(dict(PRM,seed=q),lgb.Dataset(X[g].astype(np.float32),Y[g]*1e4,weight=w/w.mean()),300).save_model(f"work/r4/final/tree_model_{q}.txt")
if __name__=="__main__": fit_last(); print("saved",g if 0 else "")
