"""Prepare an offline inspection or an explicit change set. Never edits a native file."""
from pathlib import Path
import argparse,json,hashlib,math,os
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def prepare():
 p=argparse.ArgumentParser()
 p.add_argument('part',type=Path);p.add_argument('--out',required=True,type=Path)
 p.add_argument('--drawing',action='store_true')
 p.add_argument('--change',action='append',nargs=4,metavar=('DIMENSION','FROM','TO','UNIT'))
 p.add_argument('--catalog',type=Path,help='before-part.json from inspect on this exact revision')
 args=p.parse_args()
 src=args.part.resolve(strict=True);out=args.out.resolve()
 if src.suffix.lower()!='.sldprt':p.error('Native part required')
 dr=src.with_suffix('.SLDDRW')
 if args.drawing and not dr.is_file():p.error('Expected same-stem SLDDRW')
 def relative(f):
  try:return os.path.relpath(f,out.parent)
  except ValueError:return str(f)
 job=dict(id='work',file=relative(src),sha256=sha(src),drawing=args.drawing,
          drawingSha256=sha(dr) if args.drawing else '',changes=[])
 if args.change:
  if not args.catalog:p.error('Inspect this revision first')
  model=json.loads(args.catalog.read_text('utf-8-sig'))
  if model['filename']!=src.name or sha(args.catalog.parent/src.name)!=job['sha256']:p.error('Part revision changed')
  if args.drawing and sha(args.catalog.parent/dr.name)!=job['drawingSha256']:p.error('Drawing changed')
  job['configuration']=model['config']
  for name,a,b,u in args.change:
   matches=[d for d in model['dims'] if name in (d['key'],d['key'].split('@')[0])]
   if len(matches)!=1 or not matches[0]['candidate']:p.error('Provide one eligible full dimension name')
   driver=matches[0]
   if u not in ('mm','in'):p.error('Use mm or in')
   start,end=float(a),float(b)
   if not math.isfinite(start+end) or end<=0 or abs(start-end)<1.e-7:p.error('Invalid requested value')
   if not math.isclose(driver['si'],start*(.001 if u=='mm' else .0254),abs_tol=1.e-9):p.error('Mismatched baseline')
   job['changes'].append(dict(selector=driver['key'],ownerId=driver['ownerId'],unit=u,**{'from':start,'to':end}))
 with out.open('x',encoding='utf8')as fd:json.dump([job],fd,ensure_ascii=False,indent=1,allow_nan=False)
 print('Prepared',out)
if __name__=='__main__':prepare()
