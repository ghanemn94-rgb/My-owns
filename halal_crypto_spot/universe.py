"""Halal screen - decided by FUNCTION/CATEGORY ONLY, before any return was looked at. Dead coins stay in.

Permitted categories: L1, L2/scaling, interoperability, oracle/data, payments, storage/compute/AI-infra, enterprise.
Everything not listed is excluded. This is a researcher's screen, NOT a fatwa: have your own scholar confirm it.
"""
ALLOW = {
 "L1": """BTC ETH SOL ADA AVAX DOT ATOM ALGO NEAR ICP SUI APT TON TRX EOS A NEO ETC QTUM XTZ XEM WAVES ONT ICX IOST ZIL
          IOTA NULS WAN ONE FTM S EGLD ERD KSM CELO KLAY KAIA HBAR FLOW LUNA_OLD LUNA MINA CFX CKB SEI TIA STX KDA LSK
          GLMR MOVR ASTR AION CTXC NEBL VITE TOMO VIC STRAT STRAX ARDR QKC REI CLV ELF GXS PHB DYM SAGA BERA MON XPL
          FOGO KITE 0G VANA INIT CTK GAS ONG STEEM HIVE BTG IRIS SYS""",
 "L2_interop": """MATIC POL OP ARB STRK ZK METIS LINEA SCR SKL CELR CTSI LRC OMG LOOM MOVE MEGA ALT ERA ZKC PROVE BREV LA
          ESP QNT AXL W ZRO OMNI HYPER PARTI BICO RIF""",
 "oracle_data": "LINK BAND TRB API3 PYTH DIA RED AT GRT OCEAN DATA MDT C SXT VIDT",
 "payments": "XRP XLM LTC BCH BCHSV DGB VTC RVN XEC NANO XNO ACH COTI REQ UTK PUNDIX NPXS AMP MTL SXP",
 "storage_compute_infra": """FIL AR STORJ SC BLZ HOT WAL TAO FET AGIX RNDR RENDER IO PHA NKN IOTX JASMY HNT POND FLUX GLM GNT
          LPT THETA TFUEL RLC ANKR ARPA 2Z AIGENSYN SAHARA ALLO OPEN MIRA SIGN GPS WCT RAD CVC KEY DOCK ENS ID GAL G WLD
          POWR STPT CHR MAID""",
 "enterprise": "VET VEN VTHO WTC AMB LTO AERGO POLY POLYX FIO",
}
CATEGORY = {c: k for k, v in ALLOW.items() for c in v.split()}
# Notable exclusions and why (everything else unlisted is excluded too)
EXCLUDE_NOTES = {
 "meme": "DOGE SHIB PEPE FLOKI BONK WIF BOME TRUMP PNUT TURBO LUNC ... ",
 "lending/yield/riba": "AAVE COMP MKR LEND KAVA ONDO ENA PENDLE NEXO CREAM XVS JST SYRUP MORPHO LDO JTO EIGEN BABY SSV ...",
 "derivatives/DEX": "UNI SUSHI CAKE CRV DYDX GMX INJ HYPE ASTER SNX PERP RUNE JUP ...",
 "exchange tokens": "BNB FTT WRX (issuer earns from leverage/derivatives)",
 "gambling/prediction/fan": "FUN WIN CHZ GNO REP PROS and all fan tokens",
 "privacy": "XMR ZEC DASH ZEN XVG BEAM FIRO PIVX SCRT ROSE DUSK DCR NIGHT KMD MOB",
 "gaming/NFT/metaverse": "AXS SAND MANA GALA ENJ IMX RONIN WAXP ...",
 "gold/fiat/wrapped/leveraged/tokenised stocks": "PAXG XAUT USDC WBTC *UP/*DOWN *BULL/*BEAR AAPLB ...",
}
# Majors named in the brief: used for reporting only, never as a filter
MAJORS = "BTC ETH SOL XRP ADA LINK LTC XLM BCH FIL VET ATOM ALGO HBAR DOT AVAX NEAR ICP SUI".split()
