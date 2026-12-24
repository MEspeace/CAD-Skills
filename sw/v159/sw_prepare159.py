"""Immutable test dimensions for the nested spindle cassette. Design-study values, mm."""
from pathlib import Path
import hashlib,json,sys
PLATES={'Bed':[130,92,8,24,0], 'Block':[110,78,18,40,8], 'Cover':[128,90,10,0,26]}
TURNED={'Pin':[6,0,39,0], 'Washer':[13,6.6,2,36], 'Bush':[39,24.5,18,8], 'Stem':[22,0,26,0]}
REGIONS=('CN','US','ISO','EN','DE','UK','JP')
def jobs():
    result=[]
    for name in REGIONS:
        p=dict(name=name+'159',profile=name+'-M',projection='third' if name in ['US','UK','JP'] else 'first',live=name in ['CN','US'],depth=19.,
               design=dict(plate_LWH_bore_z=PLATES,rod_OD_ID_length_z=TURNED,x_pitch_mm=[90.,96.,90.] if name in ['CN','US'] else [90.],
                           y_pitch_mm=60.,fastener_hole_mm=7.,window_radius_mm=30.,delta_bore_per_pitch=.5,delta_stem_per_pitch=.25))
        p['hash']=hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()
        result.append(p)
    return result
if __name__=='__main__':
    with Path(sys.argv[1]).open('x',encoding='utf8') as stream:json.dump(jobs(),stream,indent=1)
