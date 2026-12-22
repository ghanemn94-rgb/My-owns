import requests,re,json,sys
S3="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
s=requests.Session()
def ls(prefix,delim=True):
    out=[];marker=""
    while True:
        r=s.get(S3,params={"delimiter":"/","prefix":prefix,"marker":marker} if delim else {"prefix":prefix,"marker":marker},timeout=60)
        t=r.text
        p=re.findall(r"<CommonPrefixes><Prefix>([^<]+)",t) or []
        k=[(x,0) for x in re.findall(r"<Key>([^<]+)</Key>",t)]
        out+= p+[a for a,b in k]
        if "<IsTruncated>true" not in t: break
        m=re.search(r"<NextMarker>([^<]+)",t); marker=m.group(1) if m else out[-1]
    return out
if __name__=="__main__":
    um=[x.split("/")[-2] for x in ls("data/futures/um/monthly/klines/")]
    sp=[x.split("/")[-2] for x in ls("data/spot/monthly/klines/")]
    json.dump({"um":um,"spot":sp},open("data/symbols.json","w"))
    print(len(um),len(sp)); print([x for x in um if not x.endswith("USDT")][:60]); 
    print([x for x in um if re.match(r"(XAU|XAG|PAXG|TSLA|NVDA|SPY|QQQ|AAPL|COIN|MSTR|HOOD|AMZN|GOOG|META|INTC|CRCL|PLTR|SPX|NAS|US|TQQQ|SOXL)",x)])
