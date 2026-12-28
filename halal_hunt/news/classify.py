"""Function-only classification of every coin named in an event. Written BEFORE any price of these events was downloaded.
Order: 1) CATEGORY of halal_crypto_spot/universe.py  2) ALLOW_NEW below  3) EXCLUDE below  4) anything else = unknown = excluded.
canon(ticker, exchange, date) first turns a ticker into one coin id, because the same letters can be another coin on another exchange or in another year.
A researcher's screen, not a fatwa. Output: data/news/classification.csv and a copy next to this file."""
import pathlib, sys
import pandas as pd
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent.parent / "halal_crypto_spot"))
from universe import CATEGORY

ALLOW_NEW = {k.strip(): (c, w.strip()) for c, block in {
"L1": """XAN|Anoma, settlement network (distributed operating system) for user intents
FLETA|Fleta layer-1 platform
ETZ|EtherZero, fork of Ethereum without fees, layer-1
CRW|Crown, proof-of-stake layer-1 for business applications
EVER|Everscale layer-1
ORBS|Orbs, public execution network used next to other chains
CAMP|Camp Network, layer-1 that records rights in works
CC|Canton, layer-1 for regulated institutions
RITUAL|Ritual, layer-1 for AI computation
PHAROS|Pharos layer-1
AE|smart-contract layer-1 with state channels (aeternity)
ARK|layer-1 framework for linked blockchains
BTM|Bytom, layer-1 for registering and moving assets
CMT|CyberMiles, layer-1 for commerce smart contracts
CENNZ|CENNZnet layer-1 for business applications
CORE|Core DAO, bitcoin-secured layer-1
DESO|DeSo, layer-1 that stores social data on chain
ELA|Elastos, layer-1 plus peer-to-peer internet runtime
EMC|Emercoin, layer-1 with name and certificate records
ETHW|proof-of-work fork of Ethereum, layer-1
FLR|Flare, layer-1 with built-in data feeds
FNSA|Finschia (LINE) layer-1, later merged into Kaia
FX|Function X layer-1
GO|GoChain layer-1
HDAC|Hdac, layer-1 for connected devices
IGNIS|child chain of Ardor, layer-1 platform
IP|Story, layer-1 that records rights in works
ITC|IoT Chain layer-1
KAS|Kaspa, proof-of-work layer-1
NAS|Nebulas layer-1
NXS|Nexus layer-1
NXT|Nxt layer-1
PCHAIN|PCHAIN (ticker PI on Upbit), multi-chain layer-1
PEAQ|layer-1 for machines and devices
QLC|Qlink, layer-1 for telecom services
SKYCOIN|Skycoin layer-1 and mesh network (ticker SKY on Binance in 2018)
TRUE|TrueChain layer-1
TT|ThunderCore layer-1
VSYS|V Systems layer-1
XION|XION layer-1
XYM|Symbol, layer-1 of the NEM group
STABLE|layer-1 whose use is stablecoin payments""",
"L2_interop": """MANTA|Manta Pacific, Ethereum layer-2 (the older private-payment product is not the token's main function)
B2|BSquared, Bitcoin layer-2
BTR|Bitlayer, Bitcoin layer-2
ES|Eclipse, Ethereum rollup with the Solana virtual machine
ALIGN|Aligned, verification layer for zero-knowledge proofs
VFY|zkVerify, chain that checks zero-knowledge proofs
AURORA|Ethereum-compatible layer-2 on NEAR
AVAIL|data availability layer for rollups
BOBA|Boba optimistic rollup, layer-2
DBR|deBridge, message and transfer protocol between chains
FSN|Fusion, cross-chain key management
FUELNET|Fuel Network, Ethereum rollup (ticker FUEL from 2024)
HEMI|Hemi, layer-2 linking Bitcoin and Ethereum
KEEP|Keep Network, off-chain secret containers and Bitcoin bridge
MAPO|MAP Protocol, cross-chain message relay
MERL|Merlin, Bitcoin layer-2
MNT|Mantle, Ethereum layer-2
NEON|Neon EVM, Ethereum compatibility layer on Solana
NTRN|Neutron, interchain smart-contract chain of Cosmos
OBT|Orbiter, bridge between rollups
ORC|Orbit Chain, cross-chain hub
OST|OpenST, side chains for business tokens
POA|POA Network, Ethereum side chain
RDN|Raiden, payment-channel layer-2 for Ethereum
REN|RenVM, moves coins between chains (counted from 2020; before that it was a dark-pool exchange)
SOON|SOON, rollup stack using the Solana virtual machine
SYND|Syndicate, framework for application rollups
T|Threshold, merger of NuCypher and Keep: key management and Bitcoin bridge
TAC|TAC, Ethereum-compatible chain linked to TON
TAIKO|Taiko, Ethereum rollup
TANSSI|Tanssi, infrastructure for launching linked chains
TOKAMAK|Tokamak Network, layer-2 platform (ticker TON on Upbit until February 2024)
VBK|VeriBlock, lends Bitcoin's security to other chains
ZETA|ZetaChain, layer-1 for cross-chain contracts
ZKJ|Polyhedra, zero-knowledge proofs for cross-chain messages
ZRC|Zircuit, Ethereum rollup""",
"oracle_data": """AMO|AMO Labs, market for vehicle data
SAPIEN|human-labelled data for AI training
TRUST|Intuition, open knowledge graph
ZKP|zkPass, proofs of private web data for contracts
DIMO|open network for vehicle data
FORT|Forta, threat-detection data network
GEOD|Geodnet, positioning-data network
NCT|PolySwarm, malware-detection data market
OBSR|Observer, weather-data network
PRQ|PARSIQ, blockchain data service
RSS3|open-web data network
SQD|Subsquid, blockchain data indexing network
TNT|Tierion, anchors proofs of data in blockchains
TRAC|OriginTrail, supply-chain knowledge graph
UPP|Sentinel Protocol, security threat data
XYO|XYO, location-data oracle""",
"payments": """XPR|Proton (later XPR Network), payment and identity chain
CTR|Centra, crypto debit card (function only; a proven fraud since April 2018)
MOBI|Mobius, payment and data interface for shops and devices
VELO|Velo, settlement network for payment firms
BCD|Bitcoin Diamond, payment-coin fork of Bitcoin
GRS|Groestlcoin, payment coin
KTA|Keeta, payment network
MTH|Monetha, payment and trust service for shops
PAY|TenX, card payments with crypto
PCI|Paycoin (Korea), shop payments
VIA|Viacoin, payment coin
ZBC|Zebec, streaming of wage payments""",
"storage_compute_infra": """CMCT|Crowd Machine, rented computing power (function only; later a fraud case)
MEDIA|Media Network, shared content-delivery bandwidth
H|Humanity, identity verification network
HEI|Heima, new name of Litentry: on-chain identity data
CYS|Cysic, network that rents out proof and AI computation
JCT|Janction, rented GPU computing
OPG|OpenGradient, verifiable AI computation network
WMTX|World Mobile, shared telecom network
ABT|ArcBlock, platform for building decentralised applications
AIOZ|AIOZ Network, storage, streaming and AI compute nodes
AKT|Akash, decentralised cloud computing
ALEPH|Aleph.im, decentralised storage and computing
ATH|Aethir, rented GPU computing
BTT|BitTorrent, file sharing and the BTFS storage network
FLOCK|FLock.io, decentralised AI training
GRASS|Grass, shared bandwidth and web data for AI
ICNT|Impossible Cloud Network, storage
IRYS|Irys, data-storage chain
LAMB|Lambda, decentralised storage
LIT|Litentry, on-chain identity data (until 2025, when the ticker passed to an exchange)
META|Metadium, decentralised identity
MXC|MXC, low-power wireless network for sensors
NU|NuCypher, key management and access control for data
POKT|Pocket Network, decentralised node access (RPC)
QSP|Quantstamp, security audits of smart contracts
SAFE|Safe, smart-account wallet infrastructure
SHDW|Shadow (GenesysGo), storage network
SNM|SONM, rented fog computing
SUB|Substratum, decentralised web hosting""",
"enterprise": """TEMCO|supply-chain data platform
EDR|Endor, predictive analytics for businesses
HPO|Hippocrat, new name of Humanscape: health-data platform
TONE|TE-FOOD, food traceability
AVT|Aventus, business chain for logistics and ticketing
DKA|dKargo, logistics data chain
DRGN|Dragonchain, business blockchain platform
FCT2|FirmaChain, electronic contracts
HUM|Humanscape, health-data platform
INS|Insolar, business supply-chain platform
MED|MediBloc, health-data platform
MOD|Modum, supply-chain monitoring
MVL|MVL, vehicle and mobility data ledger
SOLVE|Solve.Care, health-care administration
WABI|Tael/Wabi, anti-counterfeit supply chain
WPR|WePower, trading of renewable-energy supply contracts"""}.items() for k, w in (l.split("|") for l in block.strip().splitlines())}

EXCLUDE = {
"meme coin": """CLANKER M B TOKEN 1000CAT 1000CHEEMS 1000SATS 1MBABYDOGE ACT BAN BANANAS31 BOME BONK BRETT BROCCOLI714 BROCCOLIF3B CAT CHEEMS CHILLGUY DEGEN DOGE DOGS DOGINME FARTCOIN FLOKI GIGA GOAT HIPPO JELLYJELLY KEYCAT KOMA LUNC MELANIA MEME MEW MOG MOODENG MUBARAK MYRO NEIRO NEIROETH NOT ORDI PENGU PEOPLE PEPE PIPPIN PNUT PONKE POPCAT RATS SHIB SIREN SLERF SPX SUNDOG TOSHI TRUMP TST TURBO TUT USELESS USTC WHY WIF GRIFFAIN BOB BABA_MEME BIRB TROLL MARSCOIN BASECAT CASHCAT GIGGLE MEMEFI HMSTR CATI X SPORTFUN 42 4 BULLA BEAT NOICE PYBOBO WET JUPITER MEME2 FUN1""",
"lending, borrowing, staking yield or other interest-like product": """EL AKRO BEL BKX BLOOM SKY_MAKER STSOL BARD CPOOL EVAA FOLKS IR MEZO GAIB MILK BMT OBOLX_X AAVE ALCX ALPACA ALPHA ANC AVNT BABY BANK BASIC BB BETA BFC BLAST BOND BZRX CFG CFI CREAM CTC CRPT COMP CVX DF DOLO EIGEN ENA ETHFI EUL FARM FIDA FIS FLUID FORTH FRAX FXS GFI HAEDAL HBD HARD HIFI HUMA IPO_X JST JTO KERNEL KAVA KMNO LAYER LBA LDO LEND LEVER LINA LISTA LQTY LSETH MBOX MDA MITO MKR MNDE MORPHO MPL MSOL MTL_X NEXO ONDO OM MANTRA OGN PENDLE PLUME PUFFER QI RCN RDNT REZ RESOLV RPL RSR SALT SD SFP SKYX SOLV SPELL SPK SSV STAKE STO STRIKE SWELL SYRUP TREE TRIBE TRU UFT UNFI USUAL VAI WELL WING XCN XVS YALA YFI YFII YB INV RGT EVX CRE_X BR AUTO FOLD KP3R BADGER BIFI CBETH WBETH BETH BDOT BNSOL JITOSOL EPS EPX APR AVL COOKIE_X REEF ACA RAMP SWRV KEEP_X HEGIC SUSD SPA DEFI_X WCFG LISTAX TURTLE SOPH_X SANC BMT_X EDEN OBOL MIR TBTC_X EZ""",
"exchange of tokens or derivatives (DEX, broker, launch pad)": """VALOR TITAN ANY FLM PRCL RBN RNT THE TROY TCT NOM HOME EDGE GENIUS OPN LAB INX GWEI JEX 0X 1INCH ACX AERO AEVO ALEX ANT_X APX ASTER AUCTION AVA_X BAKE BAL BANANA BLUR_X BNT BOT BQX BR_X BSW BTS NBS BURGER C98 CAKE CETUS CHESS COSMOSDYDX COW CP CRV CTX DDX DEEP DEXE DEXT DODO DRIFT DYDX DYP EDO EDGEX ELX F FOR GMX GNS GRVT GVT HFT HYPE IDEX INJ JOE JUP JUP_CB KNC KRL KWENTA LCX LIGHTER LIT_LIGHTER LTR_X MAV MDX METEORA MMT MYX NGC OAX ORCA ORDER ORN OSMO PERP PNG POLS QUICK RAY RAYSOL RUNE SNX SPARTA SRM STG SUN SUSHI SWFTC SYN TKO UNI VELODROME VELVET WINGS WOO XTER_X ZRX REN_OLD PRL_OLD BFT TRADOOR ZORA_X AVANTIS CYPH_X AIOT_X PUMP PUMPBTC VVV_X FF ETHOS VGX STRM_X BIT""",
"exchange token": "BNB CRO FTT WRX MCO COCOS_X BMX_X GT_X KAN",
"gambling, prediction market or fan token": """ACM AFC ALPINE ASR ATM BAR CHZ CITY CND EDG FUN GNO INTER JUV LAZIO NAP OG PORTO PROS PSG REP SANTOS SPURS WIN PREDICT TRUTH_X QTCON SOC PORTOX SWARMS_X""",
"privacy coin or mixer": """AZTEC ALEO BCN BEAM DASH DCR DUSK EFI ENG FHE FIRO HC HSR HOPR KMD MOB NAV NIGHT NIL PIVX ROSE SCRT SPHR TORN TUBE XHV XMR XVG XZC ZAMA ZEC ZEN CLOAK MYST OXT PART_X ZKP_X""",
"gaming, NFT, metaverse, media or social application": """MIX MBX PLX FITFI TAVA ALT_ARCHLOOT DFA GST CARV COCOS DCT GST MUSE NFT APENFT PLY TNSR TTC MARO XMON DOOD FORM CROSS EPT KGEN CARDS OL POWER PICA KEYFI_X A2Z A8 ACE ACS AGLD AI AI_SLEEPLESS ALICE AMC_X ANIME APE AQT ATA_X AUDIO AXS B3 BEAMX BEAM_MC BIGTIME BLUR BNX BORA CAMP_X CBK COMBO COS COSM CPT CRE CYBER D DAR DEGO DENT DMT DREP EDU ENJ ERN ESPORTS EVZ GALA GAME2 GHST GMT GODS GOM2 GTC GTO GIFTO GUN HIGH HOOK HUNT HVH ICNX_X ILV IMX ITAM KARRAT L3 LOKA LRDS LUN LWA MAGIC MANA MASK MAVIA MBL MC ME MLK MOC MOCA MONA MVC NFP NFT_X NOTX NXPC OAS ONIT ORB PDA PIRATE PIXEL PLA PLAY PORTAL PRIME PXL PYR RARE RARI RFR RLY ROA RON RONIN SAND SHELL_X SLP SNGLS SOMI SONIC SOPH SPRT SSX STMX STORM SUPER TLM TOWNS TVK UKG VANRY VEE VIB VIBE VOXEL WAX WAXP WEMIX WITCH XAI XTER YGG ZORA ZTX SNT KAITO UXLINK LRC_X BLESS_X POE BTRST FLZ LBC""",
"AI agent token or application token without a network function": """AGI_DELYSIUM SHELL COAI ELSA THQ TRUTH PORT3 SENT RECALL US TA AI16Z AIXBT ALCH ARC AVAAI CGPT COOKIE FAI PROMPT SWARMS VIRTUAL VVV ZEREBRO BIO GPT AIOT HOLO KGEN_X PIEVERSE SKYAI WLFI""",
"stablecoin, fiat, gold, wrapped, leveraged or tokenised stock": """BVND NGN UGX JNT ARW STBL WETH WSOL USDCE USDTE FUSDC FUSDT AFN AZN BHD BND BYN CLP CNY CRC CZK DKK DOP DZD EGP ETB GEL GNF HKD HRK ILS ISK JOD KGS KHR KRW KWD KZT LAK MAD MMK NOK NZD OMR PAB PHP PKR QAR RUB SAR SDG SEK TJS TND TRY TWD TZS UYU UZS XAF XOF
AAOIB AMDB AVGOB BABAB CBRSB COINB CRCLB DRAMB EWYB GLWB GOOGLB HOODB IBMB INTCB LITEB METAB MRVLB MSFTB MSTRB MUB NBISB NOKB PLTRB QCOMB RKLBB SKHYB SNDKB SOXLB SPCXB SPYB TSLAB TSMB WDCB ARMB INR OGOLD PSGOLD AEUR AUD BFUSD BGBP BIDR BKRW BUSD BTCB BTCST BTCU BTCUSD1 CZK DAI ETHUSD1 EUR EURC EURI EUROC FDUSD GBP GUSD GYEN IDRT JPYC KGST MUSD MXNB NBT OUSD PAX PAXG PLN PYUSD RAI RENBTC RLUSD RWUSD SBD STABLE_X TBTC TUSD TUSDB U UAH USD USD1 USDC USDE USDG USDP USDS USDSB USDT UST WAMPL WBTC WNXM XAG XAU XAUT XPD XPT XUSD ZAR DGD BRL ARS MXN COLP COP RON_FIAT SGD CHF EURT QCAD ETHBEAR ETHBULL BULL BEAR BTCAUCTION COIN50 GIGADEV_X AAPL AMD AVGO BABA CBRS COPPER EWJ GPRO HK0625 HPO_X INTER_X MSFT MU NATGAS NVDAB QCOM QQQ QQQB SNDK SOFI SPACE SPCX SPY TSLA TSM UNITREE VIX XPDX TMTG AMC APLD APLDX ANTHROPIC OPENAI FIGHT_X SPCXUSD1 BHP BOA BP CL CRW_X BZ XAGX SKHY SOXL POWER_X""",
"advertising, loyalty, fund, fraud case or other function outside the allowed list": """AHT IHT INDEX PAL UPI RAVE BTCDOM ADT ADX AID ALLOX_X APPC ARN ASM AST AMP2 ANT AVA BAT BCPT BID BLUE BRD BTU BUSDX CDT CHAT COVAL COVER CTR CVP DAWN DLT DNT DTA EASY EMC2 FOX FRONT FUEL ICN IQ IOP LUMIA MATH MCO2 MDAX MFT MITH MLN MULTI NCASH NEST NMR OCN PERL PLU PMA PNT POWR_X PPT PROM PRO QKX RPX RVR SAFEMOON_X SHPING SPND SRN STRN TIME TNB TRIG TSHP TWT UMA VDX VFY_X VIDTX VRA WICC WOM WOZX XNK YOYO ALPHAX DAC DAD DDXX ARKM ARKMX OOKI ATA UP TRIGX GAIB_X KRX_X""",
}
EXCL = {c: why for why, s in EXCLUDE.items() for c in s.split() if not c.endswith("_X") and c not in ALLOW_NEW}

# ---- one ticker, several coins. (exchange or "*", first day, last day) -> coin id
SPECIAL = {
 "TON": [("Upbit", "2018-01-01", "2024-02-14", "TOKAMAK")],
 "AGI": [("Binance", "2017-01-01", "2021-12-31", "AGIX"), ("Bithumb", "2023-01-01", "2099-01-01", "AGI_DELYSIUM"), ("*", "2022-06-01", "2099-01-01", "AGI_DELYSIUM")],
 "BEAM": [("Binance", "2018-01-01", "2023-06-30", "BEAM"), ("*", "2023-07-01", "2099-01-01", "BEAM_MC")],
 "JUP": [("Coinbase", "2022-01-01", "2023-12-31", "JUP_CB")],
 "PI": [("Upbit", "2018-01-01", "2020-12-31", "PCHAIN")],
 "SKY": [("Binance", "2017-01-01", "2022-12-31", "SKYCOIN"), ("*", "2024-01-01", "2099-01-01", "SKY_MAKER")],
 "FUEL": [("*", "2024-06-01", "2099-01-01", "FUELNET")],
 "LIT": [("*", "2025-10-01", "2099-01-01", "LIT_LIGHTER")],
 "LUNA": [("*", "2017-01-01", "2022-05-27", "LUNA_OLD")],
 "AMP": [("Upbit", "2017-01-01", "2020-12-31", "AMP2")],
 "MET": [("*", "2025-01-01", "2099-01-01", "METEORA")],
 "BLT": [("*", "2017-01-01", "2020-12-31", "BLOOM"), ("*", "2024-01-01", "2099-01-01", "BLT_2024")],
 "PRL": [("*", "2025-01-01", "2099-01-01", "PRL_2025")],
 "REN": [("*", "2017-01-01", "2019-12-31", "REN_OLD")],
 "ACT": [("*", "2017-01-01", "2023-12-31", "ACT_ACHAIN")],
 "META": [("Binance", "2017-01-01", "2099-01-01", "META_OTHER"), ("Coinbase", "2017-01-01", "2099-01-01", "META_OTHER"), ("*", "2025-01-01", "2099-01-01", "META_OTHER")],
 "MNT": [("Binance", "2017-01-01", "2023-04-30", "MNT_FIAT")], "XNO": [("Bithumb", "2017-01-01", "2099-01-01", "XENO_TOKEN")], "MANTA": [], "TONE": [], "T": [("*", "2017-01-01", "2021-12-31", "T_OLD")], "B": [], "CC": [("*", "2017-01-01", "2024-12-31", "CC_OLD")], "ES": [("*", "2017-01-01", "2024-12-31", "ES_OLD")], "H": [("*", "2017-01-01", "2024-12-31", "H_OLD")],
 "CAMP": [("*", "2017-01-01", "2024-12-31", "CAMP_OLD")], "ZKP": [("*", "2017-01-01", "2024-12-31", "PANTHER")], "TRUST": [("*", "2017-01-01", "2024-12-31", "TRUST_OLD")],
 "ALT": [("*", "2017-01-01", "2023-12-31", "ALT_ARCHLOOT")], "VELO": [("Coinbase", "2017-01-01", "2099-01-01", "VELODROME")], "STRIKE": [], "BCC": [("Binance", "2017-01-01", "2018-12-31", "BCH")],
 "ANT": [("*", "2017-01-01", "2024-12-31", "ANT")],
 "RON": [("Bithumb", "2024-01-01", "2099-01-01", "RONIN")],
 "S": [("*", "2017-01-01", "2024-11-30", "S_OLD")],
 "A": [("*", "2017-01-01", "2025-04-30", "A_OLD")],
 "W": [("*", "2017-01-01", "2024-03-31", "W_OLD")],
 "G": [("*", "2017-01-01", "2024-06-30", "G_OLD")],
 "HOT": [("Bithumb", "2017-01-01", "2020-12-31", "HOT_HYDRO")],
 "AUTO": [("Bithumb", "2017-01-01", "2020-12-31", "AUTO_CUBE")],
 "TRUE": [], "KEY": [],
}
ALIAS = {"CGLD": "CELO", "WAVE": "WAVES", "BCHABC": "BCH", "BCHSV": "BCHSV", "BSV": "BCHSV", "BCHA": "XEC", "WAXL": "AXL", "WLUNA": "LUNA_OLD", "GXC": "GXS", "MEDX": "MED", "ZETACHAIN": "ZETA", "CORECHAIN": "CORE", "MANTLE": "MNT",
         "HOLOCHAIN": "HOT", "LUNA2": "LUNA", "ZBCN": "ZBC", "BTTC": "BTT", "0X": "ZRX", "SONICSVM": "SONIC", "AGIXT": "AGIX", "PUNDIAI": "FX", "MIOTA": "IOTA", "RNDR": "RNDR"}


def canon(c, exchange="*", when="2024-06-30"):
    d = str(pd.Timestamp(when).date())
    for ex, a, b, to in SPECIAL.get(c, []):
        if ex in ("*", exchange) and a <= d <= b: return to
    return ALIAS.get(c, c)


def classify(cid):
    """-> (allowed, category, reason, source)"""
    if cid in CATEGORY: return True, CATEGORY[cid], "listed in halal_crypto_spot/universe.py", "universe.py"
    if cid in ALLOW_NEW: c, w = ALLOW_NEW[cid]; return True, c, w, "added here"
    if cid in EXCL: return False, "excluded", EXCL[cid], "added here"
    if cid.endswith(("UP", "DOWN", "BULL", "BEAR")) and len(cid) > 5: return False, "excluded", "leveraged token", "added here"
    return False, "unknown", "function not established from memory with confidence: excluded by rule", "added here"


if __name__ == "__main__":
    both = set(ALLOW_NEW) & set(EXCL); dup = set(ALLOW_NEW) & set(CATEGORY); bad = set(EXCL) & set(CATEGORY)
    print("allowed new", len(ALLOW_NEW), "| excluded named", len(EXCL), "| in both:", both, "| allowed twice:", dup, "| excluded but in universe.py:", bad)
