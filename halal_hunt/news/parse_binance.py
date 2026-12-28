"""Binance announcement titles (public CMS list + article text) -> rows (one per coin). No price is used here."""
import json, pathlib, re
import pandas as pd
RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "news" / "raw"
QUOTES = "USDT BUSD USDC FDUSD TUSD USD BTC ETH BNB TRX XRP PAX USDS NGN RUB TRY EUR GBP AUD BRL UAH ZAR IDRT BIDR BKRW DAI BVND VAI PLN RON ARS JPY MXN CZK COP DOGE DOT AEUR EURI USDP UST USD1 XUSD U".split()
STOP = set("""USDS USD USDT BUSD USDC FDUSD TUSD USDM COINM BNB UTC APR VIP AM PM NFT API FAQ OTC ETF P2P DEFI BSC BEP2 BEP20 ERC20 IEO II III AI1 XX TRADFI NEW ALL THE AND FOR
  FTX BLVT TOKEN COIN AD CEO UK US EU MATIC1 QUARTERLY PRE-MARKET NYSE NASDAQ STP TWAP BTCDOM""".split())
MULTI = re.compile(r"^(1000000|1000|1M|10000)(?=[A-Z])")


def base(s):
    """strip multiplier prefixes used by futures and some spot symbols (1000SATS stays: that is the listed name)"""
    return s if s in ("1000SATS", "1000CAT", "1000CHEEMS", "1MBABYDOGE") else MULTI.sub("", s)


def kind_of(t):
    x = t.lower()
    if re.search(r"auto deleveraging|live video|is live sharing|api users|will be hosting|statement on ico|twitter|ama with", x): return "other", "other"
    if re.search(r"tradfi|bstocks?|tokenized securit|stock token|equity", x): return "other", "stocks"
    if re.search(r"copy trading|grid|trading bots? services$|rebate|convert|portfolio|auto-invest|loan|vip|collateral|\bearn\b|competition|index|contest|vouchers", x) and not re.search(r"new trading pairs|launchpool|hodler|megadrop|will list", x): return "other", "service"
    if re.search(r"\boptions?\b", x): return "other", "options"
    if re.search(r"futures|perpetual|quarterly|delivery contract", x):
        if re.search(r"leverage (?:tiers|&|and)|maximum leverage|delist|funding|settle|tick size|adjust|multiplier|update|maintenance|conclude|remov|delay", x): return "other", "futures_admin"
        if re.search(r"new listings", x): return "other", "futures_recap"
        if re.search(r"quarterly|bi-quarterly|delivery", x) and "perpetual" not in x: return "other", "futures_quarterly"
        if re.search(r"launch|will list|lists|adds?\b|contract", x): return "futures", ("pre_market" if "pre-market" in x or "pre market" in x else "coin_m" if "coin-m" in x else "usd_m")
        return "other", "futures_admin"
    if re.search(r"margin|leveraged token|borrow", x): return "other", "margin"
    if re.search(r"postpone|will be advanced|brought forward|delayed|listing postponed", x): return "other", "timing"
    if re.search(r"delist|cease trading", x): return "delisting", "delist"
    if re.search(r"removal of .*(pair|spot)|remove .*pairs?", x): return "other", "pair_removal"
    if re.search(r"monitoring tag|seed tag", x) and not re.search(r"will list|and list|lists ", x): return "other", "tag"
    if re.search(r"token swap|mainnet swap|mainnet &|rebrand|redenominat|renam|migration", x) and not re.search(r"will list|lists |opens trading", x): return "other", "swap"
    if "launchpool" in x: return "new_spot", "launchpool"
    if "hodler airdrop" in x: return "new_spot", "hodler"
    if "megadrop" in x: return "new_spot", "megadrop"
    if re.search(r"lottery draw|subscription launchpad and will open|discount sale and will open|distribution .*and .*(will|open)|completes .*will open trading", x): return "new_spot", "open_trading"
    if re.search(r"token sale|launchpad", x): return "new_spot", "launchpad"
    if re.search(r"will list |lists |will end the .*pre-market|will list$", x) and not re.search(r"trading pair|stable coin", x): return "new_spot", "list"
    if re.search(r"open trading for|opens trading|trading on binance", x): return "new_spot", "open_trading"
    if re.search(r"trading pairs?|quote pairs|trading market|markets?\b", x): return "new_pair", "pair"
    if re.search(r"^binance will add [a-z0-9(]+", x): return "new_spot", "list"
    return "other", "other"


PAIR = re.compile(r"\b([A-Z0-9]{1,14})\s?/\s?(" + "|".join(sorted(QUOTES, key=len, reverse=True)) + r")\b")
PAR = re.compile(r"\(\s*\$?([A-Z0-9]{1,12})\s*\)")


def coins_of(title, kind, sub, text):
    """-> (coins, markets, where found)"""
    t = title.replace("Ⓢ", "S"); T = (text or "").replace("Ⓢ", "S")
    if kind in ("new_pair",) or sub == "pair_removal":
        P = PAIR.findall(t)
        if not P: P = PAIR.findall(T[:2500])
        d = {}
        for b, q in P:
            if b not in ("AM", "PM") and not b.isdigit(): d.setdefault(b, set()).add(q)
        return list(d), {b: ",".join(sorted(q)) for b, q in d.items()}, "pair"
    if kind == "futures":
        s = re.sub(r"(USDS?|USDT|BUSD|USDC|COIN)\s*-\s*M(argined)?|Coin-Margined|\b(\d+)x\b", " ", t, flags=re.I)
        W = re.findall(r"\b([A-Z0-9]{2,20})\b", s); out = []
        for w in W:
            w = re.sub(r"(?<=.)(USDT|BUSD|USDC|USD)$", "", w)
            if w in STOP or w.isdigit() or not re.search("[A-Z]", w) or w in QUOTES[:6]: continue
            if base(w) not in out: out.append(base(w))
        if "USDS-M TOKEN Perpetual" in t: out = ["TOKEN"]
        if not out or "multiple" in t.lower():
            for w in re.findall(r"\b([A-Z0-9]{1,16}?)(?:USDT|USDC|BUSD|USD)\b", T[:3000]):
                if w not in STOP and re.search("[A-Z]", w) and base(w) not in out: out.append(base(w))
            return out, {}, "text"
        return out, {}, "title"
    if t.startswith("Qtum Trading"): return ["QTUM"], {}, "manual"
    if "Hard Fork Complete" in t: return [x for x in PAR.findall(t) if x != "BCH"] or ["BCHA"], {}, "manual"          # only the new coin of the fork is listed
    c = [x for x in PAR.findall(t) if (x not in STOP or x in ("THE", "FOR", "USDS", "TUSD", "FDUSD", "BUSD", "USDC", "U", "USD1")) and not x.isdigit()]
    if c: return list(dict.fromkeys(c)), {}, "paren"
    s = re.sub(r"\bon \d{4}/.*|- .*", "", t)
    m = re.search(r"(?:Lists?|Will Add|Delist|Winner(?: -)?|Trading For|Trading for|Adds)\s+(.*)", s)
    W = re.findall(r"\b([A-Z0-9]{2,12})\b", m.group(1) if m else t)
    return [w for w in dict.fromkeys(W) if w not in STOP and re.search("[A-Z]", w)], {}, "caps"


DATE = re.compile(r"(20\d\d)[-/](\d\d?)[-/](\d\d?)\s+(\d\d?):(\d\d)\s*([AP]M)?\s*\(?UTC\)?")


OPENS = re.compile(r"(?:open(?:s|ing|ed)? (?:the )?trading|trading (?:pairs? )?(?:will |to )?(?:be )?(?:open|start|begin|commence|available)|will (?:then )?list|start trading|trading for|listing time|spot listing)[^\n]{0,260}?" + DATE.pattern)


def first_time(text):
    """the first UTC time that stands behind words about the opening of trading, else the first UTC time in the text"""
    m = OPENS.search(text or "") or DATE.search(text or "")
    if not m: return None
    y, mo, d, h, mi, ap = m.groups(); h = int(h) % 12 + (12 if ap == "PM" else 0) if ap else int(h)
    try: return pd.Timestamp(int(y), int(mo), int(d), h, int(mi))
    except ValueError: return None


def rows():
    det = {json.loads(l)["code"]: json.loads(l) for l in open(RAW / "binance_detail.jsonl", encoding="utf8")}; out = []; seen = set()
    for cat in (48, 161, 49, 93, 128):
        for l in open(RAW / f"binance_cms_{cat}.jsonl", encoding="utf8"):
            a = json.loads(l)
            if a["code"] in seen: continue
            seen.add(a["code"]); t = a["title"].strip(); k, s = kind_of(t)
            if cat not in (48, 161) and not (k in ("new_spot", "delisting") and s in ("launchpad", "launchpool", "megadrop", "hodler", "list", "delist")): continue
            if cat not in (48, 161) and s != "delist" and not re.search(r"introducing|will list|lists |announc", t, re.I): continue
            x = det.get(a["code"], {}).get("text"); cs, mk, how = coins_of(t, k, s, x)
            out.append(dict(exchange="Binance", ts=pd.Timestamp(a["releaseDate"], unit="ms"), kind=k, subkind=s, coins=cs, markets=mk, how=how, title=t, cat=cat, code=a["code"],
                            url="https://www.binance.com/en/support/announcement/" + a["code"], trade_start=first_time(x), has_text=bool(x)))
    return pd.DataFrame(out)


if __name__ == "__main__":
    R = rows(); P = R[R.ts < "2025"]
    print(P.groupby(["kind", "subkind"]).size()); print("no coins:", (P[P.kind != "other"].coins.str.len() == 0).sum())
    for _, r in P[(P.kind != "other") & (P.coins.str.len() == 0)].iterrows(): print("   ", r.ts, r.kind, r.subkind, r.title, r.has_text)
    import collections
    for k in ("new_spot", "futures", "delisting", "new_pair"):
        c = collections.Counter(x for cs in P[P.kind == k].coins for x in cs); print(k, len(c), sorted(c))
