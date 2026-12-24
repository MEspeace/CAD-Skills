import json,hashlib,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT.parent/'outputs'
NAMES=['Shaft','Bearing','Case','Gear','Plate']
PROFILES='CN-M ISO-M EN-M DE-M UK-M US-M JP-M'.split()
REQUESTS={
 'Shaft':[('Overall@Journal',156,162),('Bore@OilPassageSketch',14,16)],
 'Bearing':[('SeatDia@BearingBoreSketch',52,54),('MountDia@FeetHolesSketch',10,11)],
 'Case':[('Height@Envelope',68,72),('PortDia@BottomPortSketch',42,44)],
 'Gear':[('FaceWidth@Blank',24,27),('Bore@PassageSketch',24,26)],
 'Plate':[('Thickness@BasePlate',12,15),('HoleDia@HoleLayout',12,14)],
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=1),'utf8')
def build():
 result=[]
 for name in NAMES:
  for code in PROFILES:
   file=BASE/'SW-Five/Parts'/code/f'{name}-{code}.SLDPRT' if name!='Plate' else BASE/'SWNative/Plate01'/f'{code}.SLDPRT'
   drw=file.with_suffix('.SLDDRW')
   result.append(dict(id=name+'-'+code,file='../outputs/'+file.relative_to(BASE).as_posix(),sha256=sha(file),drawingSha256=sha(drw),drawing=True,configuration='默认',
    changes=[{'selector':key,'unit':'mm','from':first,'to':last} for key,first,last in REQUESTS[name]]))
 save(ROOT/'jobs.json',result)
if __name__=='__main__':build()
