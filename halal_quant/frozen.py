"""The three frozen architectures (read from FROZEN.json)."""
import os, json
import engine, strategies as S
HERE = os.path.dirname(os.path.abspath(__file__)); SPEC = json.load(open(f'{HERE}/FROZEN.json'))
def build(D, name): a = SPEC['architectures'][name]; return getattr(S, a['fn'])(D, **a['kw'])
def run(D, name, start, end, sig=None, **k): return engine.Book(D).run(**{**(sig or build(D, name)), 'start': start, 'end': end, **k})
