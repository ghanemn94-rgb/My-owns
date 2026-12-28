import json,glob,os,pandas as pd
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
def load():
    r=[]
    for f in sorted(glob.glob(D+'lists/*.json')):
        c=int(os.path.basename(f).split('_')[0])
        for cat in json.load(open(f))['data']['catalogs']:
            for a in cat['articles']: r.append((c,a['id'],a['code'],a['title'],a['releaseDate']))
    d=pd.DataFrame(r,columns='catalog id code title ms'.split()).drop_duplicates('code')
    d['t']=pd.to_datetime(d.ms,unit='ms'); return d.sort_values('ms').reset_index(drop=True)
