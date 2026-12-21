import sys; sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot')
from research_lib import *
sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot/research'); from common import *; print(HDR)
# rotation w/ modules
base=dict(K=3,Kx=6,ka=99.,capb=1.,vt=0.,ext=99.,tz=.15,cool=0,fill=True)
def rr(n,**k): p={**base,**k}; return run(n,rotator(**p))
for e in(1.5,1.75,2.,2.5):
    for z in(.1,.2): rr(f'rot toplock ext{e} tz{z}',ext=e,tz=z)
rr('rot toplock1.75 cool10',ext=1.75,tz=.15,cool=10)
for gm in('breadth','eth','both','avg','none'): rr(f'rot gate {gm}',gate=gm)
for sc in('m28','m14','ens','vadj'): rr(f'rot score {sc}',score=sc)
for br in('sma50','don20','donens','sma100'): rr(f'rot btcreg {br}',btcreg=br)
