"""the shipped fund system, 2010-04..2026-03: daily net return (already published) and the nights on which it owns nothing (15:57 decision, 1-minute data)"""
import sys; sys.path[:0]=["work/imp3/lead"]; import numpy as np,pickle; from v3 import *
X=pickle.load(open("work/imp3/lead/REAL.pkl","rb")); z=np.load("work/imp3/lead/FIN5.npz"); w=e3.signal(X); assert (np.asarray(X["day"])==z["REAL_d"]).all()
np.savez("work/r4/final/live.npz",days=z["REAL_d"],ret=z["REAL_new"],ret2=z["REAL_new2"],idle=(w.sum(1)==0),w=w); print(len(w),"idle nights",(w.sum(1)==0).mean().round(3),z["REAL_d"][[0,-1]])
