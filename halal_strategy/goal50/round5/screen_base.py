"""What each token IS decides whether it may be bought (no price information used). Written before any result on this universe."""
import re
W=lambda s:set(s.split())
FIAT=W("AEUR AUD BKRW BUSD DAI EUR EURI FDUSD FRAX GBP RLUSD SUSD TUSD USD1 USDC USDE USDP USDS USDSB UST USTC PAX KGST BFUSD RWUSD XUSD U USDEB VAI")          # stablecoins, fiat, yield-bearing dollars
GOLD=W("PAXG XAUT DGD"); WRAP=W("WBTC BTCB RENBTC BETH WBETH BNSOL BTCST")                                # gold-backed (DGD = Digix gold); wrapped copies of a coin already in the list
STOCK=W("""AAOIB AAPLB ADBEB ALABB AMATB AMCB AMDB AMZNB ANTB APPB ARMB ASMLB ASTSB AVGOB AXTIB BABAB BMNRB BNCB BOTB BRKBB BSPB CBRSB COHRB COINB CRCLB CRDOB CRMB CRWDB CRWVB CYPHB DELLB DJTB DRAMB EWJB EWTB EWYB EWZB EWZSB
FLNCB FRHCB FWDIB GEVB GLWB GMEB GOOGLB HIMSB HOODB HPEB IBITB IBMB IGVB INTCB INTWB IRENB IWMB JPMB KORUB KSTRB LITEB LLYB MDBB MELIB METAB MRNAB MRVLB MSFTB MSTRB MUB MUUB MVLLB NBISB NFLXB NOKB NUB NVDAB ORCLB PDDB PENGB PLTRB PYPLB QCOMB QNTB
QQQB RDDTB RKLBB SECZB SHAZB SKDDB SKHYB SKUUB SMCIB SMHB SNDKB SNXXB SOXLB SOXSB SOXXB SPCXB SPYB SQQQB STXB TMFB TQQQB TSLAB TSMB TTWOB USARB UVXYB VSTB WDCB WENB AGPUB GPROB ARTYB GSB BBB""")
MEME=W("""1000CAT 1000CHEEMS 1000SATS 1MBABYDOGE ACT ANIME BABY BANANA BANANAS31 BOME BONK BROCCOLI714 CHEEMS CAT CATI DOGE DOGS FLOKI GIGGLE HMSTR MARSCOIN MEME MUBARAK NEIRO NOT ORDI PENGU PEOPLE PEPE PNUT PUMP SHIB SLF TRUMP TST TURBO TURTLE TUT WIF WLFI 币安人生 牛来
AIXBT COOKIE GHST LUNC USUAL SATS RATS DF WIN FUN BTTC BTT NPXS PUNDIX""")-W("BABY GHST DF PUNDIX NPXS BTT BTTC USUAL COOKIE")                # NPXS/BTT are payment/file-sharing projects, not memes
LEND=W("""AAVE LEND COMP MKR SKY CREAM KAVA HARD XVS WING ALPACA ALPHA BZRX OOKI YFI YFII JST SUN ANC MIR SNX SALT RDNT EUL MORPHO SYRUP LISTA LQTY RESOLV ENA NEXO TRU BETA DF USUAL FORTH SPK DOLO HAEDAL BIFI FARM AUTO FXS CVX CRV PENDLE KERNEL SOLV TREE HUMA
CFG GFT EASY HEI MIRA UNFI BEL FIS PSG_ QUICK_ ONDO SPELL FLUX_ TRIBE RSR DUSK_ BOND BADGER ALCX TORN_ KP3R CVP ETHFI REZ PUFFER BB BARD LAYER INIT_ YB LAZIO_ CREAM_ RCN""")                                                             # lending, interest-rate, CDP / synthetic-dollar and yield-farming protocols
DERIV=W("PERP DYDX GMX GNS AEVO HYPE ASTER AVNT INJ HFT VOXEL_ DRIFT LINA MCDX SYN_ ORDER HOOK_ EDEN_ ZKC_ UMA QI WOO BMX LIT BTCST")                         # venues whose business is leveraged perpetuals / synthetics
GAMBLE=W("FUN WIN REP GNO SLP_ TRB_ OPN DGB_ MCO_"); FAN=W("ACM ALPINE ASR ATM BAR CITY JUV LAZIO OG PORTO PSG SANTOS CHZ")                     # betting / prediction markets; football fan tokens
CLEAN=lambda s:{x for x in s if not x.endswith('_')}
LEV=lambda b: bool(re.search(r'(UP|DOWN|BULL|BEAR)$',b)) and b not in W("JUP SYRUP")
def why(b):
    if LEV(b): return 'leveraged token'
    for n,s in(('stable/fiat',FIAT),('gold',GOLD),('wrapped',WRAP),('tokenised stock',STOCK),('meme',MEME),('lending/interest',LEND),('leveraged-trading venue',DERIV),('gambling/prediction',GAMBLE),('fan token',FAN)):
        if b in CLEAN(s): return n
    return ''
if __name__=='__main__':
    import pandas as pd; K=pd.read_csv('keys.csv').iloc[:,0].astype(str); b=sorted(set(K.str.split('/').str[4].str.replace('(USDT|BTC)$','',regex=True))); s=pd.Series({x:why(x) for x in b}); s.to_csv('screen.csv'); print(s.replace('','allowed').value_counts().to_dict()); print(' '.join(s[s==''].index))
