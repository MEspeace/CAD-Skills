from pathlib import Path
import sys,traceback
from review190.solid import inspect_sw
h=Path(sys.argv[1]);w=h/'sw'
for d in ['PairA','AnchorA','Public210','Public307fine']:
    for f in sorted((w/d).glob('*.SLD*')):
        if f.suffix.upper() not in ['.SLDPRT','.SLDASM']:continue
        tag=f.stem;out=h/sys.argv[2]/tag
        if out.exists():continue
        et=w/('et307' if d=='Public307fine' else 'et')/(tag+'.et.json')
        args=dict(source=f,et=et,step=f.with_suffix('.step'))
        if not args['step'].exists():args.pop('step')
        tree=f.with_name(tag+'-tree.json')
        if tree.exists():args.update(tree=tree)
        if f.with_suffix('.SLDDRW').exists():args.update(drawing=f.with_suffix('.SLDDRW'),views=f.with_name(tag+'-views.json'),pdf=f.with_suffix('.pdf'),dxf=f.with_suffix('.dxf'))
        try:
            r=inspect_sw(out,**args)
            print(tag,r['checks'],len(r['flags']),r['flags'][:3],len(r['unknown']),r['statistics'].get('DIMENSION'),r['notes'],flush=True)
        except Exception:traceback.print_exc()
