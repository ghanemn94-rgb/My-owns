# Rules for Binance announcement titles. Multi-label. Written after reading the title templates of all catalogs/years.
import re, unicodedata
import pandas as pd
L=pd.read_csv('/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/lives.csv',parse_dates=['start','end'],keep_default_na=False)
PANEL=set(L.sym)
# written name / old ticker -> panel ticker (applies only where the text matches exactly)
ALIAS={'GIFTO':'GTO','XRB':'NANO','YOYOW':'YOYO','BTTOLD':'BTT','STORMX':'STMX','TRON':'TRX'}
# names used without a ticker in titles about networks (upgrade / maintenance / fork)
NAMES=[(r'^Wallet (Maintenance|Suspension)( Extension)? for Ethereum','ETH'),(r'^Bitcoin Withdrawal Notice','BTC'),(r'Ethereum Classic','ETC'),(r'Ethereum(?! Classic| \(?ERC| Name| Fog| Network \(ERC| Network\b(?=.*on ))','ETH'),(r'Bitcoin Cash(?! ABC| SV)','BCH'),
 (r'(BNB|Binance) (Smart|Beacon) Chain|Binance Chain|opBNB|BNB Chain','BNB'),(r'\bTron\b(?! \()|\bTRON\b(?! \()','TRX'),(r'Polkadot(?! \()','DOT'),
 (r'Steem\b(?! \()','STEEM'),(r'Harmony(?! \()','ONE'),(r'Zilliqa(?! \()','ZIL'),(r'Qtum\b(?! \()','QTUM'),(r'\bSyscoin(?! \()','SYS'),(r'Ronin Network','RONIN'),(r'Cosmos Network(?! \()','ATOM')]
FIAT_STABLE=set('USDT USDC BUSD TUSD PAX USDP FDUSD USDS USDSB USD1 DAI UST USTC USTC USDE BFUSD RLUSD EURI AEUR EUR GBP AUD TRY BRL RUB UAH NGN JPY MXN PLN RON CZK ZAR ARS COP IDR BIDR BKRW IDRT BVND KRW VND USD GYEN SUSD VAI XUSD U BGBP TUSDB BTCB WBTC WBETH BETH BNSOL RENBTC PAXG XAUT XAU KGST GYEN FRAX'.split())
STOP=set('SAR MAD JPY AED KZT NFT NFTS OTC P2P APR APY VIP API SAPI SDK AMA TV FAQ KYC ICO TGE PC IOS APP AMM POR PoR ROI STP TWAP RFQ TWD UTC AM PM BSC BEP2 BEP20 BEP ERC20 TRC20 ERC MENA APAC LATAM EEA UAE US UK EU CIS CEE SEA USA F1 II III IV XS OCO AWS TF OG2 DEFI DOTECO BTCDOM ALL NEW ZERO FREE CZ CR7 GOAT HODL DYOR MGX SEPA SWIFT BLIK PIX RWA RWAS PNL CAAS DEX CEX SAFU BAB FC AC AS AVAX-C POAP MICA ADGM FZE CBM WOTD COIN USDM COINM YIR KOL KOLS LP VTC BLVT EVM'.split())
# tickers that are also words/letters: outside "Name (SYM)", pairs and strict lists they are ignored
WEAK=set('A C D G S T W U F H AI ID ME IO LA THE ONE GO OPEN NEXT HIGH SUPER GAS KEY HOT MOVE RED GUN ERA MET OG SUN WIN FUN JUST DATA'.split())
MAJOR={'BNB','BTC','ETH'}

def clean(t):
    t=unicodedata.normalize('NFKC',t.replace('Ⓢ','S').replace('ⓢ','S').replace('Ⓜ','M'))
    t=re.sub('[\u200b\u200c\u200d\ufeff\u2060]','',t)
    return re.sub(r'\s+',' ',t).strip()

def has(p,t): return re.search(p,t,re.I) is not None

STOCK=r'bStock|Commodity Options|\bStocks?\b|Dividend|TradFi|Equity|Tokenized Securit|Pre-IPO|\bADR\b|Index Perpetual|Composite Index|Quanto'
EARN=r'\bstaking\b|\bstakes?\b|\bsavings\b|locked products?|flexible products?|simple earn|binance earn|auto-invest|dual investment|dual savings|liquid swap|\bbswap\b|liquidity pool|super stake|bnb vault|yield arena|lending|earn wednesday|range bound|on-chain yields|flexible deposit|fixed deposit|swap farming|\bAPY\b|\bAPR\b|super earn|high.yield|rewards rates?\b|ALGO staking|yield(?! guild)\b'
PROMO=r'competition|tournament|giveaway|give away|(?-i:\b[Ww]in\b)|to be won|up for grabs|to be shared|\bto share\b|\bshare (a |up to |\$|\d|of )|\bpromos?\b|promotion|learn (&|and) (earn|trade)|leaderboard(?!s with)|lucky draw|(?<!bug )bounty|campaign|voucher|creatorpad|word of the day|\bquiz|challenge|\bmissions?\b|now concluded|has concluded|concludes|cashback|red packet|crypto box|welcome bonus|trading activity|\brace\b|zero[- ](maker |trading )?fee|prize pool|bonus'
DERIV=r'perpetual(?! protocol)|quarterly|delivery contract|futures contract|(?<!payment )(?<!pay )\boptions\b(?! to deposit)|coin-margined|usdt-margined|busd-margined|usds-m\b|usds-margined|coin-m\b'

def classify(t,cat):
    """returns dict(classes=[...], sub=str, phase=str) for a cleaned title"""
    C=[]; sub=''
    phase='complete' if has(r'\bcomplet(ed|es|ion)\b|(is now|are now|swap|swaps|upgrade|fork|migration|distribution|split|redenomination|maintenance|competition|work) complete\b|has distributed|is now complete|are now complete|has now concluded|have now concluded|has concluded|has ended|have ended',t) else 'announce'
    if has(r'postpone|delay|cancell?ed|will cancel|brought forward|be advanced|further notice',t) and not has(r'delist and',t): phase='update'
    if has(STOCK,t): return dict(classes=['other'],sub='stock_or_index',phase=phase)
    if has(r'Binance Alpha Will Remove',t): return dict(classes=['other'],sub='alpha_removal',phase=phase)
    if has(r'Leveraged Tokens?\b|\bBLVT\b|(ETH|BTC|BNB|XRP|EOS)(BULL|BEAR)|Cease .*(UP|DOWN)\b.*Subscription Service',t): return dict(classes=['other'],sub='leveraged_token',phase=phase)
    alpha=has(r'Binance Alpha|Binance Wallet|\bPre-TGE|Token Generation Event',t)
    # --- launchpool / launchpad / hodler airdrops / megadrop
    launch=has(r'Launchpool|Launchpad|HODLer Airdrops|Megadrop|Lottery Draw|Ticket Claim|Token Sale|\bICO\b|Discount Sale',t) and not has(r'Daily BNB Balance|BNB Vault|Statement on ICO|Learn|Updated Rules|will feature|APR to|Ellipsis|Launchpad Project Promotion|Word of the Day|Buy & Earn|Start Earning Instantly|and Launchpad Project Promotions',t)
    if launch: C.append('launchpool_or_launchpad')
    # --- tags
    if has(r'Monitoring Tag|with Seed Tags?|Introducing Seed Tags|extend the seed tag',t): C.append('monitoring_or_seed_tag_added')
    if has(r'Remov\w* the (Seed|Monitoring) Tag|Main Trading Zone',t): C.append('tag_removed')
    if has(r'Remov\w* the (Seed|Monitoring) Tag',t) and not has(r'(Extend|Include|Add)\b.*(Tag|Include)|with Seed Tag',t): C=[c for c in C if c!='monitoring_or_seed_tag_added']
    marg=has(r'\bmargin\b',t); der=has(DERIV,t)
    # --- spot listing
    pairs=has(r'Trading Pairs?\b|Trading Market\b|\b[A-Z0-9]+/[A-Z0-9]{3,} (Market|Trading)\b|Quote Pairs',t)
    lst=False
    if phase!='update' and not der and not marg:
        if has(r'\b(will |to |has )?(resume listing of|continue to list|list|lists|listed)\b',t) and not has(r'app store|listing fee|official(ly)? listed|vote to list campaign|fake listing|listings? work|listing information|token list\b|tokens list\b|results\b(?!.*will list)|new listings',t) and not (pairs and not has(r'\band (will )?lists? ',t)): lst=True
        if has(r'Will Open Trading|To Open Trading For|Opens? Trading For|and Will Open Trading|^Qtum Trading on Binance$|Distributes .* and Adds .* Markets|Will Add Gas \(ANC\) for Trading|^Binance Will Add [A-Z]{2,6}(,|\()',t) and not marg and not has(r'supports? trading on',t): lst=True
        if has(r'^Introducing .*(HODLer Airdrops|on Binance Launchpool|on Binance Megadrop)|Double Launch',t): lst=True
        if has(r'(leveraged|options?|stable ?coin saving|P2P|convert|payment|loan)',t) and not has(r'\([A-Z0-9]+\)',t): lst=False
    if lst: C.insert(0,'listing_spot')
    # --- new pair
    if pairs and phase!='update' and (not marg or has(r'^Notice on New Trading Pairs',t)) and not der and has(r'\b(adds?|added|adding|lists?|opens?|new|addition|relist)\b',t) and not has(r'delist .*Pair(?!.*add)|convert|\bOTC\b|P2P|spot grid|copy trading$|vote to|^Notice of Removal|Trading Fee(s)? for|extends|^Binance Launches|fiat zones|Trading Bots Services for|New Trading Bots Services|removes? ',t) and not (lst and not has(r'pairs?',t)): C.append('new_pair')
    # --- delisting spot
    if has(r'\bdelist(s|ed|ing)?\b',t):
        if marg or der or has(r'futures|loan|staking|options|leveraged|liquid|earn\b|contract|trading pairs?|P2P|vote to delist(?!.*will delist)|EEA users',t) and not has(r'will delist (?!all|multiple)[A-Z0-9]+( \(|,| and| on)',t) or has(r'futures|margin|loans? ',t): sub='deriv_margin_loan_delist' if not has(r'trading pairs?',t) or marg or der or has('futures',t) else 'pair_removed'
        elif phase=='update' or has(r'access criteria|updates? on|notice regarding|delisted tokens|update on|vote to delist(?!.*will delist)|has delisted|withdrawals of',t): sub='delist_update'
        else: C.append('delisting_spot')
    if has(r'Removal of [A-Z0-9]+ from Binance Margin',t): sub='deriv_margin_loan_delist'
    if has(r'Removal of .*Pairs?|Remov\w+ .*Trading Pairs?|Removal of (Margin|Spot|Isolated|Cross)',t) and not has('zone|bots',t): sub=sub or ('deriv_margin_loan_delist' if marg else 'pair_removed')
    # --- margin / futures / options added
    add=has(r'\b(launch|launches|launched|list|lists|relaunch|adds?|added|enabled|enables|new listings?|available|will add)\b',t)
    neg=has(r'copy trading|convert .*(pre-market|to standard)|contract size|last price|leverage and margin tiers|leverage & margin|liquidity provider|collateral|borrow|interest rate updates|maximum leverage|tick size|trading bot|index-linked|market maker|affiliate|referral|function|feature|battles|asset conversion|delist|to suspend|leaderboards|platforms?$|mobile app|margin interest|leverage tiers|program|insurance|leverage limits|auto-transfer|RFQ Multi|Windows PC|Margin Pro$|^Tiered Leverage|Interest Rate Reduction|Short Options Strateg|Margin Mode Now',t)
    if phase!='update' and add and (der and has(r'futures|perpetual|options|contracts?',t) or marg or has(r'Binance Alpha and Binance Futures|Convert.*Futures|on Earn.*Futures',t)) and not (neg and not has(r'on (cross|isolated) margin|(cross|isolated) margin pairs|and launch|will launch .*perpetual|trading enabled',t)) and cat!=93 and not has(PROMO.replace('zero[- ](maker |trading )?fee','zzz').replace('|promotion','').replace('|voucher',''),t): C.append('margin_or_futures_added')
    if 'margin_or_futures_added' not in C and cat!=93 and phase!='update' and has(r'\badds? .* on (cross|isolated) margin|listing on isolated margin|\bto support .*assets.*delist|^USDT-Margined .*listing',t) : C.append('margin_or_futures_added')
    # --- upgrades / forks
    if has(r'(network|mainnet|protocol|chain|contract|token|istanbul|constantinople|petersburg|merge)\)?\s*(2\.0 )?upgrades?\b|hard ?forks?|ethereum merge|(?<!system )upgrade supported|scheduled upgrade|upgrade & hard|network migration|EVM integration|ETHW\b|nightingale upgrade|(taproot|shapella|wallet|dencun|pectra|fusaka) upgrade|network’?s? \w+ upgrade',t) and not has(r'system (upgrade|maintenance)|\bstock|account|\bAPI\b|link program|contract swap/upgrade|network infrastructure|token upgrade to|platform upgrade|\bmine\b|mining|pool announcement|copy|perpetual|convert adds',t) and cat!=93: C.append('network_upgrade_or_fork_support')
    # --- swaps / renames
    if has(r'(token|mainnet|contract|coin)s?\)? (swaps?|migrations?)\b|token (upgrade to|merge)|mainnet token|\bswap[^.]* to [A-Z(]|redenominat|re-?brand|\brenam(ed|ing|e)\b|update the ticker|ticker change|deadline|final swap|mainnet integration and swap|old tokens|token swaps?|swap plan|conversion of old|swap information',t) and not has(r'liquid swap|swap farming|perpetual|binance (lending|savings|funding|earn)|wallet integration|^Binance Completes Integration|SAFU|convert to|network migration|\bperp\b|similar names|swap to win|swap mission',t): C.append('token_swap_or_rename')
    # --- airdrops
    recurring=has(r'has distributed .*\b(GAS|ONG|VTHO|NPXS|BTT|WIN)\b|Distribution of GAS & VTHO|distributes sxp in',t)
    if has(r'airdrop|distribut|lockdrop|dissolution',t) and not launch and not lst and not recurring and not has(r'airdrop campaign|super stake|staking reward|voucher|\bcampaign|airdrop portal|leveraged|interest distribution|trading competition|affiliate|cessation|lucky draw|rebated|beth rewards|airdrop rewards|token allocation|community coin|compensation|\bshare(d)?\b|yield arena|XPL rewards|mining rewards|facilitate crypto|sign-up bonus|word of the day|buy & earn|earning instantly|daily rewards|distribution system|super earn|rewards for 5|web3 wallet|alpha box|airdrop carnival|distribution policies|hourly calculation|yield:|flash airdrop|super airdrop|trading airdrop|boost airdrop|win \d|tournament|USDe reward|new margin accounts|will cease VTHO',t) and not (cat==93 and not has(r'holders|staking for|airdrop has now|eligible',t)):
        C.append('airdrop_support')
    if recurring: C.append('staking_or_earn_product'); sub='recurring_distribution'
    # --- wallet
    if has(r'wallet maintenance|wallet suspension|network issue|withdrawal issue|withdrawal notice|deposit issue|(deposits?|withdrawals?).*(suspen|resum|\bopen|paus|retire|ceas|disab|no longer|support)|^Binance (enables|will support) .*deposits? and withdrawals?|^Binance Will Discontinue .*(mainnet|network)|(suspen|resum|\bopens?\b|paus|ceas|clos|discontinu|disab)\w*.*(deposits?|withdrawals?)|will suspend .* trading$|supports? .*deposits|supports? .*withdrawals|integration',t) and not has(r'fiat|binance\.us|corporate accounts|\bUAH\b|\bUGX\b|\bNGN\b|via sepa|via advcash|bank|interoperable tokens list|EVM integration|integration and swap|launches|futures|pay\b',t) and not lst:
        if has(r'suspend \w+ trading',t): sub='trading_halt'
        elif has(r'integrat',t): sub=sub or 'network_integration'
        else: C.append('wallet_maintenance')
    # --- earn & promo
    e=has(EARN,t) and not has(r'taker|dailly',t)
    if has(r'on (Simple )?Earn\b',t): e=True
    core=[c for c in C if c not in('wallet_maintenance',)]
    if e and not launch and not recurring and 'token_swap_or_rename' not in C and not has(r'margin adds|delist',t) and 'network_upgrade_or_fork_support' not in C: C.append('staking_or_earn_product')
    p=has(PROMO,t)
    if cat==93:
        if not C or (has(r'competition|tournament|giveaway|learn|quiz|to be won|challenge|trade ',t) and 'staking_or_earn_product' in C): C.append('trading_competition_or_promo')
    elif p and not launch and not (e and not has(r'competition|tournament|giveaway|learn|quiz|to be won|to share|promo',t)): C.append('trading_competition_or_promo')
    if not C:
        C=['other']
    if not sub:
        if has(r'\bconvert\b',t): sub='convert'
        elif has(r'loan|collateral|borrow',t): sub='loan_collateral'
        elif has(r'leverage|margin tier|funding rate|tick size|contract size|step size',t): sub='trading_parameters'
        elif has(r'\bburn\b',t): sub='burn'
        elif has(r'trading suspended|suspend .*trading|trading halt|resume trading|resume$|trading suspension',t): sub='trading_halt'
        elif has(r'community coin',t): sub='community_vote'
        elif has(r'change in tokenomics',t): sub='tokenomics_change'
        elif phase=='update' or has('listing will be suspended',t): sub='postponed_or_changed'
        elif alpha: sub='alpha'
    if has(r'Innovation Zone',t): sub='innovation_zone'
    return dict(classes=list(dict.fromkeys(C)),sub=sub,phase=phase)

TOK=r'(?<![A-Za-z0-9$\-+.#’\'“])([A-Z0-9]{1,12})(?![A-Za-z0-9+]|-[A-Z0-9]|[.][A-Z0-9])'
QUOTES='USDT|USDC|BUSD|FDUSD|TUSD|USD|USDS|PAX|BTC|ETH|BNB|EUR|TRY|AUD|GBP|BRL|RUB|UAH|JPY|BIDR|IDRT|BKRW|DAI|BVND|TRX|XRP|DOGE|NGN|ZAR|PLN|RON|ARS|MXN|CZK|COP|USD1|USDE|UST|DOT|VAI|U|EURI|AEUR|USDP|USDSB'
def norm(s):
    s=s.upper(); s=ALIAS.get(s,s)
    if s not in PANEL:
        m=re.match(r'^(1000000|10000|1000|1M)([A-Z]{2,})$',s)
        if m: return m.group(2)
    return s
def tickers(t,info,cat):
    """returns list of (sym,role,how). role: main | airdropped | staked | tag_removed | new_name"""
    C=info['classes']; sub=info['sub']
    if sub in('stock_or_index','alpha_removal','leveraged_token'): return []
    seg=[(t,'main')]
    out=[]
    if 'tag_removed' in C and 'monitoring_or_seed_tag_added' in C and has(r'and Remove|, Remove|& Remove',t):
        i=re.search(r'(,| and| &)\s*Remove',t).start(); seg=[(t[:i],'main'),(t[i:],'tag_removed')]
    elif 'tag_removed' in C: seg=[(t,'tag_removed')]
    elif 'launchpool_or_launchpad' in C:
        m=re.search(r'(by staking|by locking|with bnb at|using the|with retroactive|subscribe your|lock your|: subscribe to)',t,re.I)
        if m: seg=[(t[:m.start()],'main'),(t[m.start():],'staked')]
    elif sub=='deriv_margin_loan_delist' and 'margin_or_futures_added' in C and re.search(r'Delist',t):
        i=re.search(r'(,|\band|&)?\s*Delist',t).start(); seg=[(t[:i],'main'),(t[i:],'deriv_delisted')]
    elif sub=='network_integration':
        # "A on X Network and B on Y Network": every part "<coins> on" counts, the network names behind "on" do not
        parts=re.split(r'\band (?=(?:[^()]*?\([A-Z0-9]{1,12}\)|[A-Z0-9]{2,12}) on )',t)
        cut=[re.search(r' on .*(Network|Chain|Arbitrum|One|EVM)',x) for x in parts]
        if any(cut): seg=[(x[:m.start()] if m else x,'main') for x,m in zip(parts,cut)]
    elif 'airdrop_support' in C:
        m=re.search(r'\b(for|to)\b(?=[^()]*(\([A-Z0-9]+\))?.*\b(Holders|Users)\b)',t,re.I) or re.search(r'\bto\b(?= [A-Z][\w. ]*\([A-Z0-9]+\))',t)
        if m: seg=[(t[:m.start()],'airdropped'),(t[m.start():],'main')]
    strict=any(c in C for c in('monitoring_or_seed_tag_added','tag_removed','delisting_spot','margin_or_futures_added','new_pair','listing_spot')) or sub in('deriv_margin_loan_delist','loan_collateral','convert','trading_parameters')
    for s,role in seg:
        used=[]
        for m in re.finditer(r'\(\s*([A-Za-z0-9]{1,12})(?:\s*/\s*([A-Z0-9]{2,10}))?\s*\)',s):
            x=m.group(1)
            if not re.search('[A-Z]',x) or sum(ch.islower() for ch in x)>1: continue
            before=s[:m.start()].rstrip()
            if not before or x in('UTC','BSC','BEP2','BEP20','ERC20','TRC20'): continue
            if x=='ANC' and before.endswith('Gas'): x='GAS'
            if x=='RON' and before.endswith('Ronin'): x='RONIN'
            if x=='GMT' and has(r'\d\s*(AM|PM)?$',before): continue
            out.append((norm(x),role,'paren')); used.append(m.span())
            pass
        for m in re.finditer(r'(?<![A-Za-z0-9/])([A-Z0-9]{1,12})\s?/\s?('+QUOTES+r')(?![A-Za-z0-9])',s):
            out.append((norm(m.group(1)),role,'pair')); used.append(m.span())
        if has(r'perpetual|contract|futures|options|margin|leverage|tick size|funding|perp\b',t):
            for m in re.finditer(r'(?<![A-Za-z0-9/])([A-Z0-9]{1,12}?)(USDT|USDC|BUSD|USD)(?![A-Za-z0-9])',s):
                if m.group(0) in FIAT_STABLE|{'FDUSD','TUSD','BUSD','GUSD','XUSD','BFUSD','RLUSD','SUSD','CUSD','PYUSD','RWUSD','USDUSD'}: continue
                b=m.group(1)
                if m.group(2)=='BUSD' and norm(b) not in PANEL and norm(b+'B') in PANEL: b+='B'
                out.append((norm(b),role,'contract')); used.append(m.span())
        paren=any(o[2]=='paren' and o[1]==role for o in out)
        for m in re.finditer(TOK,s):
            if any(a<=m.start()<b for a,b in used): continue
            if paren and role!='staked' and any(c in C for c in('listing_spot','launchpool_or_launchpad')) and not('network_upgrade_or_fork_support' in C): break
            x=m.group(1)
            nx=re.search(r'\([A-Za-z0-9]+\)',s[m.end():])
            if nx and len(s[m.end():m.end()+nx.start()])<45 and not re.search(r'[,&/:]|\b(and|to|for|on|in|of the|with|from|token swap|upgrade)\b',s[m.end():m.end()+nx.start()],re.I): continue
            if paren and 'token_swap_or_rename' in C and not re.search(r'\b(to|of|and|for|from) $',s[:m.start()]): continue
            if 'launchpool_or_launchpad' in C and re.search(r'Will Open Trading for .',s) and m.start()<s.index('Will Open Trading for'): continue
            if x in MAJOR and re.search(r'\bICO\b.*Session|Session.*\bICO\b',s): continue
            if not re.search('[A-Z]',x) or x in STOP or re.fullmatch(r'\d+[KMBX]?',x): continue
            pre=s[:m.start()]; post=s[m.end():]
            if x in MAJOR or x in('BUSD','USDT','USDC'):
                if has(r'(\d[\d,.]*[KM]?\s*|\bin\s|worth of |up to )$',pre) or has(r'(vs|&|and) $',pre) and cat==93 : continue
                if 'trading_competition_or_promo' in C and not (has(r'(trade|buy|stake|deposit|borrow|subscribe to|mine)\s$',pre) or has(r'^\s(trading|staking|savings|locked|flexible|simple earn|competition|tournament|special|futures|options|perpetual)',post)): continue
            if x in WEAK and not strict and not re.match(r'^\s*(Trading|Staking|Locked|Flexible|Savings|Tournament|Competition|Tokens?\b|Learn|Holders|Race|Futures|Liquid|Network|Distribution|Airdrop|Deposits?|Withdrawals?|Mainnet)',post) and not has(r'(trade|stake|distributed|distributes|distribution of|swap to|withdrawals? of|deposits? of|(distribut\w+|holders).*(,|&|and)|(january|february|march|april|may|june|july|august|september|october|november|december)) $',pre): continue
            if x=='AI' and not strict: continue
            if x=='A' and not (strict and re.search(r'(,|&|and|Include|Delist) $',pre) and re.match(r'(,| &| and| on)',post)): continue
            if x in('AI','T','S','C','D','G','W','ID','ME','IO','THE','LA') and strict and not (re.search(r'(,|&|and|Include|for|Delist|Launch|Margined|Adds?|USDS-M|Trade|adding) $',pre,re.I) or re.match(r'^(,| &| and| on (Cross|Isol))',post)): continue
            if (x in PANEL or x in ALIAS or strict) and x not in('ANNOUNCED','CZ','DOG'): out.append((norm(x),role,'token'))
    if not [o for o in out if o[1]=='main'] or any(c in C for c in('wallet_maintenance','network_upgrade_or_fork_support')):
        if any(c in C for c in('wallet_maintenance','network_upgrade_or_fork_support','airdrop_support','token_swap_or_rename')):
            s0=t
            for p,x in NAMES:
                if re.search(p,s0) and x not in[o[0] for o in out]: 
                    if (sub=='network_integration' or has(r'tokens on|via the|via ',t)) and not has('^Wallet Maintenance',t): continue
                    out.append((x,'main','name'))
    if 'launchpool_or_launchpad' in C and info['phase']!='complete' and not re.search('Lists|Will Open Trading',t) and has('Launchpad|Ticket Claim',t) and not any(o[1]=='staked' for o in out): out.append(('BNB','staked','inferred'))
    mains={o[0] for o in out if o[1]=='main'}
    out=[o for o in out if not(o[1]=='airdropped' and o[0] in mains)]
    res=[];seen=set()
    for o in out:
        if (o[0],o[1]) in seen: continue
        if o[1]=='staked' and (o[0],'main') in seen: continue
        seen.add((o[0],o[1])); res.append(o)
    return res
