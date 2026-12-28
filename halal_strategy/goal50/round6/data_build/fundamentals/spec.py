"""Hand-made mapping panel ticker -> DefiLlama protocols / chains and CoinMetrics assets (all checked by project NAME, see map.csv).
APP lines:   TICKER | DefiLlama ids or P:<parent slug> (+ = also, - = minus) | own-token symbols besides the ticker | note
CHAIN lines: TICKER | DefiLlama chain names (;) | extra protocol ids | note"""
APP = """
1INCH|P:1inch|ST1INCH|1inch
2Z|P:doublezero||DoubleZero
ACX|1207||Across bridge
AERO|P:aero-protocol -1799 -3302 -4249||Aerodrome / Aero; the Velodrome versions are kept for VELODROME, which still trades as its own token
AMP|143||Flexa; AMP is its collateral token, so the value locked is AMP itself (tvl_exown is about 0)
ANKR|278||Ankr liquid staking (the RPC business is not on DefiLlama)
ANT|2501||Aragon
ANY|591|MULTI|Anyswap = Multichain before the rename
MULTI|591|ANY|Multichain bridge
API3|1339||Api3
AST|2954||AirSwap (not 'Astra' or 'Astatine')
AUCTION|3369||Bounce Finance
BOT|3369|AUCTION|Bounce under its first ticker (not BOT Chain)
AXL|P:axelar-network||Axelar (not 'Axl Inu')
AXS|6102||Axie Infinity
BAKE|602||BakerySwap
BAL|P:balancer||Balancer
BANANA|3336||Banana Gun (not BananaFarm / opBANANA)
BICO|1578||Biconomy Hyphen bridge (not the exchange Biconomy.com)
BIO|6881||Bio Protocol
BLUR|P:blur||Blur
BNT|P:bancor|VBNT|Bancor
BSW|P:biswap||Biswap
BURGER|1295||BurgerSwap
C98|P:coin98-protocol||Coin98
CELR|801||Celer cBridge
CETUS|P:cetus|XCETUS|Cetus
CGPT|3582||ChainGPT launchpad
COW|2643||CoWSwap (not Milky Cow / Fwog.fun / Coinwind)
DEGO|4358||Dego Finance
DODO|P:dodo||DODO
ENS|2519||Ethereum Name Service
ENSO|5741||Enso
ERA|8368||Caldera (not Eteria)
ERN|377||Ethernity Chain
FLM|P:flamingo||Flamingo Finance
GHST|673||Aavegotchi
GLM|3224||Golem Network
GPS|P:goplus-security||GoPlus Security
GRT|5010||The Graph
GTC|2518||Gitcoin
HFT|1447||Hashflow
HNT|6631||Helium Network
HOLO|7622||Holoworld AI (not Holo = HOT)
HYPER|7468||Hyperlane (not HyperTek)
ILV|447|SILV,SILV2|Illuvium
JOE|P:trader-joe|SJOE,VEJOE|LFJ / Trader Joe
KAITO|P:kaito|SKAITO|Kaito
KEEP|124||Keep Network (tBTC v1)
KNC|P:kyberswap|KNCL|KyberSwap
LINK|P:chainlink||Chainlink; fees = LINK oracle requests + fee aggregator only, most service revenue is off-chain
LPT|6613||Livepeer
LRC|126||Loopring
MAGIC|1350||Treasure (not Magic Land)
MAV|P:maverick-protocol|VEMAV|Maverick
MBOX|1058||MOBOX
MDX|334||MDEX
MET|P:meteora||Meteora
MLN|225||Enzyme Finance (ex Melon)
MMT|6005||Momentum on Sui (not MyMetaTrader)
NFP|7613||NFPrompt
NMR|P:numerai||Numerai
OPEN|7197||OpenLedger (not OpenWorld)
ORCA|P:orca||Orca (not OrcaDAO)
ORN|P:orion-protocol||Orion Protocol (not Orion Money)
PERL|236||PerlinX
PNT|547||pNetwork (not Pheasant Network)
POLS|1078||Polkastarter
POND|5607||Marlin
PROVE|9531||Succinct
PYR|4325||VulcanDex (Vulcan Forged)
PYTH|P:pyth||Pyth Network
QUICK|P:quickswap +2173|DQUICK|QuickSwap; both lives (1:1000 split 2023-07) are the same project
RARE|3144||SuperRare (not Rarify)
RAY|P:raydium||Raydium
RED|6627 +6112||RedStone oracles (not the Redstone chain)
REN|117||RenVM
RENDER|7966|RNDR|Render Network
RNDR|7966|RENDER|Render Network before the token change
REQ|6305||Request Network
SAND|1065||The Sandbox
SAPIEN|8465||Sapien
SHELL|7612||MyShell (not Shell Protocol)
SIGN|8299||Sign
SNT|6356||Status (the Status L2 'Nova Network' came after the panel life)
SRM|145 +284|MSRM|Serum
STG|1571 +4831|VESTG|Stargate V1+V2; DefiLlama now files them under LayerZero (bought 2025-08), here they stay with STG
SUPER|1093||SuperVerse (ex SuperFarm)
SUSHI|P:sushi|XSUSHI|Sushi
SXP|237||Swipe
SXT|7210||Space and Time
SYN|P:synapse||Synapse (not SynLev); nETH is bridged ETH, not an own token
T|P:threshold-network||Threshold Network (tBTC v2, thUSD)
THE|P:thena|VETHE|THENA
TLM|4974||Alien Worlds
TNSR|4640|TENSOR|Tensor NFT market; DefiLlama writes the symbol TENSOR, its price id 'tensor' is checked against the panel price
TORN|148||Tornado Cash
TWT|P:trust-wallet||Trust Wallet
UNI|P:uniswap||Uniswap (interface fees of Uniswap Labs not included)
VELODROME|1799 +3302 +4249|VELO|Velodrome V1-V3
VIRTUAL|5575||Virtuals Protocol
W|1541||Wormhole / Portal
WAL|6032||Walrus Protocol (not WhaleEx)
WNXM|P:nexus-mutual|NXM|Nexus Mutual; wNXM is the wrapped NXM
YGG|3235||Yield Guild Games
ZAMA|7793||Zama
ZRO|P:layerzero -1571 -4831||LayerZero without Stargate (see STG)
ZRX|P:0x-protocol +2116||0x
"""
CHAIN = """
0G|0G||0G chain
A|Vaulta;EOS EVM||Vaulta = EOS after the rename
EOS|Vaulta;EOS EVM||EOS; DefiLlama files it as Vaulta
ACE|Endurance||Fusionist's chain Endurance (DefiLlama lists ACE as its coin)
ADA|Cardano||Cardano
AE|Aeternity||Aeternity
AGLD|Adventure Layer||Adventure Gold's own L2
AIGENSYN|Gensyn||Gensyn chain
ALGO|Algorand||Algorand
APE|ApeChain||ApeChain (from 2024-10; before that nothing)
APT|Aptos||Aptos (not Apricot)
AR|Arweave||Arweave
ARB|Arbitrum||Arbitrum One
ASTR|Astar||Astar
ATOM|CosmosHub||Cosmos Hub
AVAX|Avalanche||Avalanche
BAND|BandChain||BandChain
BCC|Bitcoincash||Bitcoin Cash under the ticker BCC
BCH|Bitcoincash||Bitcoin Cash (smartBCH side chain not added)
BCHABC|Bitcoincash||Bitcoin Cash after the split
BEAMX|Beam||Beam gaming chain (ex Merit Circle), not the privacy coin BEAM#0
BERA|Berachain||Berachain
BNB|BSC||BNB Smart Chain (exchange business and opBNB not included)
BTC|Bitcoin||Bitcoin
BTT|Bittorrent||BitTorrent Chain (launched 2021-12)
BTTC|Bittorrent||BitTorrent Chain
CELO|Celo||Celo
CFX|Conflux||Conflux
CHR|Chromia||Chromia (not Chronos)
CLV|CLV||Clover / CLV
COTI|Coti||Coti
CYBER|Cyber||Cyber L2
DASH|Dash||Dash
DOT|Polkadot||Polkadot relay chain / Asset Hub, not its parachains
DUSK|Dusk||Dusk
DYM|Dymension||Dymension
EDU|EDU Chain||EDU Chain (Open Campus)
EGLD|MultiversX||MultiversX (ex Elrond)
ERD|MultiversX||Elrond under its first ticker
ELF|aelf||aelf (not Elf Finance)
ETC|EthereumClassic||Ethereum Classic
ETH|Ethereum||Ethereum
FIL|Filecoin||Filecoin
FLOW|Flow||Flow (not Velocimeter)
FOGO|Fogo||Fogo
FTM|Fantom||Fantom
G|Gravity by Galxe||Gravity chain of Galxe
GALA|Gala||GalaChain
GLMR|Moonbeam||Moonbeam
GNO|Gnosis||Gnosis Chain (gas is xDAI; GNO is the staking token)
GO|GoChain||GoChain
GRAM|TON||The Open Network after the ticker change TON -> GRAM
TON|TON||The Open Network (not Tokamak)
HBAR|Hedera||Hedera
HEMI|Hemi||Hemi
ICP|ICP||Internet Computer
ICX|Icon||ICON
IMX|Immutable zkEVM||Immutable zkEVM (the older StarkEx ImmutableX is not added)
INIT|Initia||Initia
IOTA|IOTA;IOTA EVM||IOTA
IOTX|IoTeX||IoTeX
KAIA|Kaia||Kaia
KLAY|Kaia||Klaytn; DefiLlama files it as Kaia
KDA|Kadena||Kadena
KITE|KiteAI||Kite AI chain (not Lets Get HAI, whose token is also KITE)
KSM|Kusama||Kusama
LINEA|Linea||Linea
LSK|Lisk||Lisk (L2 since 2024; earlier L1 not on DefiLlama)
LTC|Litecoin||Litecoin
LUNA#0|Terra Classic||Terra before 2022-05
LUNA#1|Terra2||Terra 2 from 2022-05
MANTA|Manta||Manta Pacific
MANTRA|MANTRA||MANTRA chain
MATIC|Polygon||Polygon PoS
POL|Polygon||Polygon PoS after MATIC -> POL
MEGA|MegaETH||MegaETH
METIS|Metis||Metis
MOVE|Movement||Movement (not BlueMove / Mover)
MOVR|Moonriver||Moonriver
NEAR|Near||NEAR chain (NEAR Intents only inside eco_*)
NEO|NEO||Neo N3
GAS|NEO||GAS = fee token of Neo; same chain data as NEO
NTRN|Neutron||Neutron
NULS|Nuls||Nuls
ONE|Harmony||Harmony
ONT|Ontology;OntologyEVM||Ontology
ONG|Ontology;OntologyEVM||ONG = fee token of Ontology; same chain data as ONT
OP|OP Mainnet||OP Mainnet (Superchain income from other chains not included)
OSMO|Osmosis|383|Osmosis chain + its native DEX
RUNE|THORChain|412|THORChain native fees + its native DEX
PLUME|Plume Mainnet;Plume||Plume
PROM|Prom||Prom
REI|REI||REI Network
RIF|Rootstock||Rootstock; RIF is the ecosystem token, gas is paid in RBTC
RONIN|Ronin||Ronin
ROSE|Oasis Emerald;Oasis Sapphire||Oasis (not the 'Rose' DEX)
S|Sonic||Sonic
SAGA|Saga||Saga
SCR|Scroll||Scroll
SCRT|Secret||Secret Network
SEI|Sei||Sei
SKL|SKALE;SKALE Europa||SKALE
SOL|Solana||Solana
SOMI|Somnia||Somnia
SOPH|Sophon||Sophon
STRAX|Stratis||Stratis EVM
STRK|Starknet||Starknet (not Strike)
STX|Stacks||Stacks
SUI|Sui||Sui
SYS|Syscoin||Syscoin
TAO|Bittensor;Bittensor EVM||Bittensor
THETA|Theta||Theta
TFUEL|Theta||TFUEL = fee token of Theta; same chain data as THETA
TIA|Celestia||Celestia
TRX|Tron||Tron
VANA|Vana||Vana
VET|VeChain||VeChain
VTHO|VeChain||VTHO = fee token of VeChain; same chain data as VET
VIC|Viction||Viction
TOMO|Viction||TomoChain = Viction before the rename
WAN|Wanchain||Wanchain
WAVES|Waves||Waves
WAXP|Wax||WAX
WLD|World Chain||World Chain
XAI|Xai||Xai gaming chain (not SideShift XAI)
XLM|Stellar||Stellar
XMR|Monero||Monero
XPL|Plasma||Plasma
XRP|XRPL||XRP Ledger
XTZ|Tezos||Tezos
ZEC|Zcash||Zcash
ZEN|Horizen EON||Horizen EON side chain
ZIL|Zilliqa||Zilliqa
ZK|ZKsync Era||ZKsync Era
"""
# CoinMetrics: on-chain activity asset, only where the asset is the coin's own ledger or its ERC-20 contract
CM_ACT = {t: t.lower() for t in "1INCH ADA ALGO ANT BAL BAT BCH BNB BTC BTG CVC DASH DCR DGB DOT ELF EOS ETC ETH GAS GNO GNT ICP KNC LINK LPT LTC MANA NEO OMG POLY POWR QNT REN SNT SRM SUSHI TRX UNI WNXM WTC XEM XLM XRP XTZ XVG ZEC ZRX".split()}
CM_ACT.update({'A': 'eos', 'BCC': 'bch', 'BCHABC': 'bch', 'BCHSV': 'bsv', 'LRC': 'lrc_eth', 'FLOW': 'flow_native', 'AVAX': 'avaxc', 'VEN': 'vet_eth'})
# CoinMetrics: estimated market cap; default = same symbol when the full name agrees, exceptions here (None = leave out)
CM_EST = {'ACE': 'ace_fusionist', 'AIGENSYN': 'ai_gensyn', 'AI': None, 'HOT': 'hot_holo', 'IOTA': 'miota', 'RONIN': 'ron', 'XNO': 'nano', 'TON': 'gram', 'GRAM': 'gram', 'VELODROME': 'velo_velodromefinance', 'LUNA#0': 'luna', 'LUNA#1': None, 'MET': 'met_meteora',
          'MTL': 'mtl_metal', 'ONE': 'one_harmony', 'OPEN': 'open_openledger', 'TAO': 'tao_bittensor', 'QUICK#0': 'quick', 'QUICK#1': 'quick_new', 'BCC': 'bch', 'BCHABC': 'bch', 'BCHSV': 'bsv', 'STRAT': None, 'LIT': None, 'EPIC': None, 'COMBO': None, 'GFT': None}
# coins with CoinMetrics data only that are chains of their own (kind 2); every other CoinMetrics-only coin is kind 1
CM_CHAIN = set("ARDR ARK AION BCHSV BCD BTG BTS CKB DCR DGB FET FIO FIRO FLUX GRS HIVE HNT IOST IRIS KMD LTO MINA NANO XNO NAS NKN PHA POLYX QKC QTUM REEF RVN SC STEEM STRAX VITE WTC XEC XEM XVG AERGO GUN CTK AXL VANRY VEN MTL RONIN".split())
# CoinMetrics follows ONE contract or ledger. From the day a coin moved to a new one, the old series is no longer the coin and is cut (known on that day): 'all' = every on-chain column, 'supply' = mcap_cm, supply_cm, mvrv
CM_CUT = {'KNC': ('2021-04-20', 'all', 'old KNC contract, KNC moved to a new one'), 'LRC': ('2019-05-06', 'all', 'old LRC contract, LRC moved to a new one'), 'ANT': ('2020-10-27', 'all', 'ANT v1, moved to ANT v2'), 'NEO': ('2021-08-02', 'all', 'Neo Legacy, moved to Neo N3'), 'GAS': ('2021-08-02', 'all', 'Neo Legacy, moved to Neo N3'),
          'WTC': ('2020-02-27', 'all', 'ERC-20 contract, moved to the own chain'), 'LPT': ('2022-02-14', 'supply', 'Ethereum contract only, most of the protocol moved to Arbitrum'), 'AVAX': ('2015-01-01', 'supply', 'C-Chain only: counts the coins on that chain, not all coins'),
          'VEN': ('2018-07-25', 'all', 'ERC-20 contract, moved to the own chain')}
# mcap known to be wrong and blanked (label days): ent -> first, last, why
MCAP_BAD = {'STRAX#1': ('2024-03-20', '2024-04-07', 'CoinMetrics had not yet applied the 1:10 token swap to the supply')}
# coins whose ledger supply is the circulating supply: mcap = CoinMetrics ledger market cap. All others: the estimated (free) supply only, never a mix of the two
LEDGER = set('BTC BCC BCH BCHABC BCHSV LTC DASH ETH ETC ZEC XVG BTG XEM DCR DGB ADA OMG GNT'.split())
# looked up and left out on purpose
OUT = {
 'BEAM': "privacy coin Beam; DefiLlama and CoinMetrics 'Beam' are the gaming chain (BEAMX)", 'DATA': "Streamr; DefiLlama 'Data Network' (DATA) is the former Story", 'FUEL': "Etherparty; DefiLlama 'Fuel Ignition' is another project", 'LIT': 'Litentry; DefiLlama LIT = Lighter, CoinMetrics lit starts after the panel life',
 'OMNI': "Omni Network; 'Omni Exchange' is another project and the stablecoin chain 'Omni' is Bitcoin's Omni layer", 'PORTAL': "Portal gaming; DefiLlama 'Portal' is Wormhole", 'STORM': 'StormX; Storm Trade / StormSwap are others', 'WINGS': 'Wings DAO; JetSwap uses the same ticker', 'ADX': 'AdEx; AtoDEX and Adrena use the same ticker',
 'AGI': 'SingularityNET; DefiLlama AGI entries are Auragi, Agility, Delysium', 'AGIX': 'SingularityNET; DefiLlama has only the staking of its own token', 'COMBO': 'Cocos-BCX / Combo; DefiLlama and CoinMetrics combo = Furucombo', 'AI': 'Sleepless AI; CoinMetrics ai_gensyn and DefiLlama Gensyn are AIGENSYN', 'ALT': 'AltLayer: no figures; Tealswap, Zeno, AptosLaunch are others',
 'PHX': 'Red Pulse Phoenix; Phoenix Finance is another', 'PHB': 'Phoenix Global; the Phoenix DEXs are others', 'SUB': 'Substratum; Subzero is another', 'SLP': 'second token of Axie; marketplace fees go to AXS', 'ZKP': 'zkPass; Panther uses the same ticker', 'FLUX': "Flux (Zelcash): no DefiLlama figures; Flux Protocol / Flux Finance are others", 'PDA': 'PlayDapp; PandaLand is another',
 'GFT': 'Gamefantasy; CoinMetrics gft = Gifto', 'EPIC': 'Epic Chain (ex Ethernity): no source found', 'SCR#': '', 'NANO': 'Nano; Nano Swap is another', 'COOKIE': 'Cookie DAO: no figures; CookieBase is another', 'FRONT': 'Frontier wallet; Frontier launchpad / Inverse FiRM are others', 'NBT': 'NanoByte: no source',
 'CTXC': 'Cortex; CortexDAO is another', 'MC': 'Merit Circle: no figures on DefiLlama, chain Beam belongs to BEAMX', 'KEY': 'SelfKey: only CoinMetrics', 'STRAT': 'Stratis before STRAX: no source', 'BOTX': '', 'PARTI': 'Particle Network; Particle (trade) is another', 'MIRA': 'Mira Network: only CoinMetrics', 'EDO': 'Eidoo: no source', 'BNX': 'BinaryX game; Binaryx Platform (RWA) is another',
 'WLD_': '', 'MATIC_CM': '', 'ACH': 'Alchemy Pay: only CoinMetrics', 'GAL': 'Galxe before the Gravity chain: only CoinMetrics', 'HEI': 'Heima: no figures', 'ROBO': 'Fabric Protocol; DefiLlama Fabric is another', 'SAHARA': 'Sahara AI; Sahara Exchange / SaharaDAO are others', 'NIGHT': 'Midnight; Morpho Midnight is another', 'SUPER_': ''}
OUT = {k: v for k, v in OUT.items() if v}
