"""the model that is shipped: same recipe as V2 (refit on the last 756 sessions), rows up to 2026-03-31. Writes tree_live_{1,2,3}.txt and night_model.npz (plain numpy)"""
import sys; sys.path[:0]=["work/r4/final"]; from v2 import *
def rows(root,a,b):
    z=prepare(root,300); X=np.concatenate([z["X"],market(z)],-1).astype(np.float32); g=z["pool"]&z["full"][:,None]&np.isfinite(z["r_close"])&np.isfinite(z["vol"]); Y=np.where(g,z["r_close"],np.nan); Y=np.clip(Y-np.nanmean(Y,1,keepdims=True),-.08,.08); q=(z["days"]>=np.datetime64(a))&(z["days"]<=np.datetime64(b)); g&=q[:,None]; return X[g],Y[g],z["vol"][g],z["days"][q]
A=rows("data/xs","2016-01-01","2024-12-31"); B=rows("locked/xsN","2025-01-01","2026-03-30"); need=756-len(B[3]); a=A[3][-need]; A=rows("data/xs",str(a),"2024-12-31"); print("sessions",len(A[3])+len(B[3]),"from",A[3][0],"to",B[3][-1],"rows",len(A[0])+len(B[0]))
X,Y,v=[np.concatenate([A[i],B[i]]) for i in range(3)]; w=1/np.maximum(v,.005); M=[]
for q in SEEDS: m=lgb.train(dict(PRM,seed=q),lgb.Dataset(X,Y*1e4,weight=w/w.mean()),300); m.save_model(f"work/r4/final/tree_live_{q}.txt"); M.append(m)
def pack(M,path):
    T=[t["tree_structure"] for m in M for t in m.dump_model()["tree_info"]]; N=max(1,max(s for s in [30])); F=np.zeros((len(T),N),np.int8); H=np.full((len(T),N),np.inf,np.float64); C=np.full((len(T),N,2),-1,np.int8); V=np.zeros((len(T),N+1),np.float32)
    for i,t in enumerate(T):
        def go(n):
            if "leaf_index" in n or "split_index" not in n: V[i,n.get("leaf_index",0)]=n["leaf_value"]; return -1-n.get("leaf_index",0)
            k=n["split_index"]; assert n["decision_type"]=="<="; F[i,k]=n["split_feature"]; H[i,k]=n["threshold"]; C[i,k,0]=go(n["left_child"]); C[i,k,1]=go(n["right_child"]); return k
        go(t)
    np.savez_compressed(path,feature=F,threshold=H,child=C,value=V,models=len(M))
pack(M,"work/r4/final/night_model.npz")
def predict(z,X):
    """average of the boosters: sum of all trees / number of models"""
    F,H,C,V=[z[k] for k in("feature","threshold","child","value")]; out=np.zeros(len(X)); X=np.asarray(X,float)
    for f,h,c,v in zip(F,H,C,V):
        n=np.zeros(len(X),int)
        while (n>=0).any(): i=np.nonzero(n>=0)[0]; k=n[i]; n[i]=c[k,(X[i,f[k]]>h[k]).astype(int)]
        out+=v[-1-n]
    return out/int(z["models"])
z=dict(np.load("work/r4/final/night_model.npz")); i=np.random.default_rng(0).integers(0,len(X),20000); a=np.mean([m.predict(X[i]) for m in M],0); b=predict(z,X[i]); print("numpy copy equals LightGBM: max difference",np.abs(a-b).max(),"typical size",a.std(),"file kB",os.path.getsize("work/r4/final/night_model.npz")/1e3)
