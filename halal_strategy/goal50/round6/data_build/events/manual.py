# hand corrections, by article code (read by a person; titles quoted in short)
ADD={ # tickers the rules cannot take safely
 '115000742491':['QTUM'],            # Qtum Trading on Binance
 '115001264372':['WTC'],             # Will Add WTC(Walton)
 '115001278191':['GAS'],'115001400271':['GAS'],
 '360022556372':['FET'],             # Host the Fetch.AI Token Sale
 'dbdba65ef8de4802b2994346a816dea1':['DATA'],'ee5b75abc0684181938efaddc546afb6':['ONE'],
 'de4d19b5a15c4efb8cbf3324733a9e8b':['TRX'],'4836b5662b234db3a64d01c9fdfd8db4':['GAS'],
 '872898e169004cd297a830d695056c25':['ONE'],'354807f7544d464fb9228a33fbf0edda':['ONE'],
 'e83f472aa1344323aad8c945d7bf23a3':['ACH'],'ce99cf0612174b30bfec0400acf8e0af':['LUNA'],
 '7a19c5d7507c45febef6fddc860d10c7':['NEBL','POND'],'8310e885e1ea42bd986d625f582c8239':['IO'],
 'fda80dfde3d842e5821f742002a6e274':['W'],'eb09a0d5617143f982cf3901ad3bdcc3':['G'],
 'ac67eead5fac4a25b85e5ff7a8024eff':['G'],'1e58a4a2bd794a4288f8552f986d2e64':['AI'],
 'ff2c835edbdb4ab6ada364f8f2aaff33':['MOVE'],'9ef64f170c4b42589716880584d17dd4':['BIO'],
 'e0be92dc9a4d464e8bb473d1d427cff3':['W'],'cc9e66e9dddb4e46bcfbdc494a2fd702':['OPEN'],
 '4bb2ca67e5614034b0a5366ffb9d95bc':['AI'],
 '6f2f8fed49c64b11a16945d9afc61ab0':['OPEN'],'96537e102f78416fb74b87aa7d377b61':['OPEN'],
 'a428fa84ac634387b6adb68406d52d25':['OPEN'],'23a8423d39f748248a86e6e5e6b0156d':['OPEN'],
 'c4c4720bb3d04a95ad7c28977e0f1a64':['NIL'],
 '458e12007c1947d482b593a9f9e0c254':['FIL'],
 'c52fa3c686be4b2b9d5df50de15847ec':['LUNA'],   # Terra Network Airdrop = the new LUNA
 '115000712612':['BTC'],'115002018452':['BTC'],'115002466071':['BTC'], # 2017 Bitcoin fork contingency plans
}
# recurring "Has Distributed <month> GAS (NEO)": GAS is the distributed coin
ADD_RX=[(r'^Binance Has Distributed \w+ GAS \(NEO\)','GAS')]
DROP={
 'ad2fd1e1d5894e87983cb8fb9a87b9c5':['BNB'],           # a network name
 '42bc5a4fad004fe6b5adb93439fa48ce':['ZEN'],'fb10ffd306454644a0fc3fafb2bc29f5':['ZEN'], # ZEN.com, a payment firm
 'a1fcc5b4de754b729e1fb8763269a791':['DOT','DASH'],   # "DOT DASH Game" = Morse code
 '185bd9a4717f44088b3be70287b8237f':['ZK'],           # zero-knowledge proof
 'abc70db36f2b4e2abf49d48ff7905d3a':['AR'],           # Argentina
 '360041070072':['ETH'],                              # ETH paid out to DGD holders
 '0542cb09b0b841dc8fde2ce5fe3dbd4c':['ETH'],         # ETH paid out to ANT holders
}
# classes that hold for one ticker only
CLS={'6d0b3851f6934ec58d4f87ac37fd19a5':{'BCH':['network_upgrade_or_fork_support']},
 '992804123d7f48d5a3824474097d46ec':{'FTT':['other']}} # FTTBUSD delisting cancelled; the contracts launched in that notice are others
# classes for the whole title
RECLASS={'458e12007c1947d482b593a9f9e0c254':['margin_or_futures_added'],'3da6632fc02d49d0ac33f2ceb6607d15':['margin_or_futures_added']}
# role corrections
ROLE={'a8ba16c0d502446788da7aa19eb4c2da':{'PNT':'main'},'c0f83ee67c864ba58ae80ebcf8eac710':{'PNT':'main'}}
# lists that stand only in the body of the article (read by a person)
BODY_RISK={'b0f241491d0e4d75aa2f8752b7bf8af5':None, # first Monitoring Tag batch: names '(SYM)' lines parsed from the body
 '7ab5677c3fe544b282259fcc8b884b0c':['BEL','BZRX','CREAM','SUSHI','WING','WNXM']} # moved into the Innovation Zone 2020-10-10
# tickers whose first panel day (first USDT trading day) is long after they were first named, checked to be the same project
SAME='AERGO AERO BAKE BIGTIME BLUR BURGER DEXE GHST IQ IRIS ONG PLUME PROM SLP TON VIDT VIRTUAL VTHO WAL GFT RONIN FRONT MANTRA'.split()
# the title date was revised on a later day (note in the body): counts as known only from then
TITLE_DATE_KNOWN={'d7c03481ae6e43c088bcab951b930053':'2025-10-17'}
# token swap / rename notices whose title names only the OLD ticker; the new ticker stands in the body (read by a person)
BODY_SWAP={
 '360028589091':['PHB'],                          # PHX -> PHB
 '4d4dcdbd266445b7b193b1f0eca27e1a':['AUCTION'],'15d3ee5164424edab3c604501e794701':['AUCTION'],   # BOT -> AUCTION
 '8bdcb060635b491d912247fb00603d4d':['PUNDIX'],'3776ecbf694a4dfda138c0d7262ea4b2':['PUNDIX'], # NPXS -> PUNDIX
 '54cc6f779ec2419ea6b94d88769a517f':['AGIX'],'ee2b5313b1004c7a9f0741fa59cbffa4':['AGIX'],     # AGI -> AGIX
 '2722e6da4f5141dd9b2fb07b5b1f3f75':['BTTC'],'1fe6400982cd41fcaefe8a88172af0f8':['BTTC'],     # BTT -> BTTC (first one edited 10 days later: left out by known_day)
 '96698a6a80f64cb1ae27f813032bfaa9':['T'],'249dfc101d104246b892d0604a623314':['T'],           # NU, KEEP -> T
 'd14ebaed2c2d40d591ad377653009151':['MULTI'],'cd39354caeee4361badf9a57e92cd5da':['MULTI'],   # ANY -> MULTI
}
# spot delisting notices without a date in the title: end of trading as written in the body (read by a person)
DELIST_DATE={'360002428872':'2018-04-08','360017720731':'2018-10-12','360023570292':'2019-02-22','360026666152':'2019-04-22',
 '360041070072':'2020-03-27','52e0db956218405b8b5eda03012a0798':'2020-06-24','895c114d247a41159cc7e4c913f42c36':'2026-04-14'}
