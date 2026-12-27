"""screen.py plus the blind review of 2026-12-27 (judged by what each project is, never by price). Rule for doubtful cases: out."""
import os,sys,importlib.util; _s=importlib.util.spec_from_file_location('screen1',os.path.join(os.path.dirname(os.path.abspath(__file__)),'screen_base.py')); _m=importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
DROP=set("BEB ZMB KMNO FOR UFT EZ RGT RAMP HIFI MFT CHIP AKRO ACA EVX MDA PPT CHESS FF BANK EDEN RE F LEVER FTT NOM PROS FORM".split())
DOUBT=set("LDO RPL JTO SSV STO EIGEN BABY JUP HOME GENIUS IDEX ZBT KAT MITO OM OGN EPS EPX VGX BCPT GVT TROY CAKE".split())
BACK=set("LIT HEI GFT MIRA SLF CATI BANANA HFT GNO".split())
def why(b): return 'review: barred' if b in DROP else 'review: doubtful' if b in DOUBT else '' if b in BACK else _m.why(b)
