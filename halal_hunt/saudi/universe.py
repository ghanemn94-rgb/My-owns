"""Master table of the Saudi main market: names, type, sector, activity screen, Nomu transfers, dead companies.
The activity screen is a researcher's screen, not a fatwa. Writes data/saudi/universe.csv"""
import json, os, glob, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'

ISLAMIC_BANKS = {1020, 1120, 1140, 1150}
CONV_BANKS = {1010, 1030, 1040, 1050, 1060, 1080, 1090, 1180}
# out for activity, with the reason (own judgement from the public description of each business)
OUT = {4280: 'Kingdom Holding: stake in a conventional bank (Citigroup) and hotels that serve alcohol',
       1111: 'exchange operator, income from trading of conventional instruments: left out for caution',
       1182: 'finance company: left out for caution', 1183: 'finance company: left out for caution',
       4081: 'finance company: left out for caution', 4082: 'finance company: left out for caution',
       4083: 'finance company: left out for caution', 4084: 'broker with margin lending: left out for caution',
       4072: 'broadcast entertainment (film, music): left out for caution', 8313: 'insurance marketplace'}
DOUBT = {1810: 'travel agency, air tickets and hotels', 1820: 'hotels and entertainment centres; cinemas since 2018',
         4240: 'fashion retail', 1830: 'fitness clubs', 4290: 'training', 2120: 'holding, minority stakes', 4130: 'investment company until 2017',
         4070: 'advertising', 4071: 'advertising', 4210: 'media group', 6015: 'restaurant chains', 6012: 'restaurants', 6018: 'fitness clubs'}
# dead or merged on the main market between 2010 and 2020 (and Samba, Dur, ... later). kind: merger = paid at the last close, failure = worth 0
DEAD = {1040: ('Alawwal Bank', 'merger', 'into SABB 1060, June 2019'), 2260: ('Sahara Petrochemicals', 'merger', 'into Sipchem 2310, May 2019'),
        8011: ('MetLife AIG ANB', 'merger', 'into Walaa 8060, Feb 2020'), 8140: ('Al-Ahlia Insurance', 'merger', 'into Gulf Union 8120, Dec 2020'),
        1310: ('Mohammad Al-Mojil Group', 'failure', 'suspended July 2012, delisted May 2017'), 7050: ('Integrated Telecom / Almutakamela', 'failure', 'suspended Feb 2013, delisted 2017'),
        8090: ('Sanad Insurance', 'failure', 'suspended Sept 2014, delisted May 2017'), 8220: ('Weqaya Takaful', 'failure', 'suspended June 2014, delisted May 2017'),
        1330: ('Al-Khodari and Sons', 'failure', 'last trade April 2019, later delisted'), 8110: ('Wafa Insurance', 'failure', 'last trade Nov 2018, later delisted'),
        6080: ('Bishah Agriculture', 'failure', 'no trade since Jan 2007, delisted May 2017'),
        1090: ('Samba Financial Group', 'merger', 'into NCB 1180, April 2021'), 4010: ('Dur Hospitality', 'merger', 'into Taiba 4090'),
        3001: ('Hail Cement', 'merger', 'into Qassim Cement 3040'), 8270: ('Buruj Insurance', 'merger', ''), 2002: ('National Petrochemical (Petrochem)', 'merger', 'into SIIG 2250'),
        8290: ('Solidarity Saudi Takaful', 'merger', ''), 8080: ('SABB Takaful', 'merger', ''), 8130: ('AlAhli Takaful', 'merger', ''), 8312: ('Alinma Tokio Marine', 'merger', '')}
SEC = {
 'energy': [2030, 2222, 2223, 2380, 2381, 2382, 4030, 4200],
 'materials': [1201, 1202, 1210, 1211, 1301, 1304, 1320, 1321, 1322, 1323, 1324, 1325, 2001, 2002, 2010, 2020, 2060, 2090, 2150, 2170, 2180, 2200, 2210, 2220,
               2240, 2250, 2260, 2290, 2300, 2310, 2330, 2350, 2360, 4143],
 'capital_goods': [1212, 1214, 1302, 1303, 1310, 1330, 2040, 2110, 2160, 2320, 2370, 4110, 4140, 4141, 4142, 4144, 4145, 4146, 4147, 4148],
 'services': [1831, 1832, 1833, 1834, 1835, 4270, 6004], 'transport': [2190, 4031, 4040, 4260, 4261, 4262, 4263, 4264, 4265],
 'durables': [1213, 2130, 2340, 4011, 4012, 4180], 'consumer_services': [1810, 1820, 1830, 4010, 4170, 4290, 4291, 4292, 6002, 6012, 6013, 6014, 6015, 6016, 6017, 6018, 6019],
 'media': [4070, 4071, 4072, 4210], 'retail': [4003, 4008, 4050, 4051, 4190, 4191, 4192, 4193, 4194, 4240, 4165],
 'food_retail': [4001, 4006, 4061, 4160, 4161, 4162, 4163, 4164], 'food': [2050, 2100, 2270, 2280, 2281, 2282, 2283, 2284, 2285, 2286, 2287, 2288, 6001, 6010, 6020, 6022, 6040, 6050, 6060, 6070, 6080, 6090],
 'health': [2070, 2140, 2230, 4002, 4004, 4005, 4007, 4009, 4013, 4014, 4015, 4016, 4017, 4018, 4019, 4021], 'banks': sorted(ISLAMIC_BANKS | CONV_BANKS),
 'finance': [1111, 1182, 1183, 2120, 4080, 4081, 4082, 4083, 4084, 4130, 4280], 'software': [7200, 7201, 7202, 7203, 7204, 7205, 7211],
 'telecom': [7010, 7020, 7030, 7040, 7050], 'utilities': [2080, 2081, 2082, 2083, 2084, 5110],
 'real_estate': [4020, 4090, 4100, 4150, 4220, 4230, 4250, 4300, 4310, 4320, 4321, 4322, 4323, 4324, 4325, 4326, 4327, 4328]}
SECTOR = {c: s for s, L in SEC.items() for c in L}

def sector(c):
    if 8000 <= c < 9000: return 'insurance'
    if 4330 <= c < 4360: return 'reit'
    if 4700 <= c < 4800: return 'fund'
    if 3000 <= c < 3100: return 'materials'
    return SECTOR.get(c, 'unknown')

def screen(c):
    """(halal flag, reason)"""
    if c in ISLAMIC_BANKS: return True, 'bank named in the protocol as Islamic'
    if c in CONV_BANKS: return False, 'conventional bank'
    if 8000 <= c < 8400: return False, 'insurer'
    if c in OUT: return False, OUT[c]
    if sector(c) == 'reit': return True, 'property fund (separate flag); loans of the fund not checked'
    if sector(c) == 'fund': return False, 'closed-end fund: left out for caution'
    return True, ('kept, activity noted: ' + DOUBT[c]) if c in DOUBT else ''

if __name__ == '__main__':
    from clean import NOMU
    Y = {}
    for l in open(f'{ROOT}/yahoo_scan.jsonl'):
        d = json.loads(l)
        if d.get('status') == 200: Y[d['code']] = d
    am = json.load(open(f'{ROOT}/argaam_map.json')); rows = []
    for c in json.load(open(f'{ROOT}/codes.json')):
        y = Y.get(c, {}); p = f'{ROOT}/raw_argaam/{c}.csv.gz'; f = l = None
        if os.path.exists(p):
            a = pd.read_csv(p, usecols=['date', 'volume']); a = a[a.volume > 0]
            if len(a): f, l = a.date.iloc[0], a.date.iloc[-1]
        h, why = screen(c); s = sector(c)
        rows.append(dict(code=c, name=y.get('longName') or y.get('shortName') or DEAD.get(c, (am.get(str(c), [0, ''])[1],))[0], argaam_id=am.get(str(c), [None])[0],
                         on_yahoo=c in Y, yahoo_type=y.get('instrumentType'), type='REIT' if s == 'reit' else 'fund' if s == 'fund' else 'equity', sector=s, halal=h, reason=why,
                         first_design=f, last_design=l, main_from=str(NOMU[c].date()) if c in NOMU else '', dead=DEAD[c][1] if c in DEAD else '', dead_note=DEAD[c][2] if c in DEAD else '',
                         source='argaam' if f else 'yahoo'))
    U = pd.DataFrame(rows); U.to_csv(f'{ROOT}/universe.csv', index=False)
    print(len(U), U.type.value_counts().to_dict(), 'unknown sector', U[U.sector == 'unknown'].code.tolist(), 'argaam', int((U.source == 'argaam').sum()))
    print('equities halal / out', U[U.type == 'equity'].halal.value_counts().to_dict()); print(U[~U.halal & ~U.sector.isin(['insurance', 'banks'])][['code', 'name', 'reason']].to_string())
