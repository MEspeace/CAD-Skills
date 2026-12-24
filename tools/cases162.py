"""Local replay tuple for each corpus. No private CAD files are in the repository."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
KEYS=['NVU320','NAT40','NVU431','NUM67','NFC163','TriCN','TriUS','NAT31','NVC225','NUM82']
def paths(h,k):
    h=Path(h);m=h.parent/'1.6.0';p=h.parent/'1.6.1'
    if k.startswith('Tri'):
        j=h/'fixture'/k
        return j/'plate.step',j/'master',j/'register.json',None
    pilot=k=='NVC225'
    return (m/'samples'/(k+'.step'),(p/'chain/pilot' if pilot else m/'master')/k,
           p/'register.json' if pilot else m/'sizes'/k/'1/machining159.json',
           p/('pilot' if pilot else 'revision')/k)

def final(h,k):
    return Path(h)/('spaced' if k in ('NUM82','NVC225') else 'draw')/k
