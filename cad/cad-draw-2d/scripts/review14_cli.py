"""Offline, local drafting. No model API. Use --base-only for preflight without AutoCAD."""
import argparse,sys,json
from project import load as strict_json
from pathlib import Path
from studio14 import sheet,derive,serial,read,write,backend,need,digest
from views14 import drawing,sw_route,witness,load
from inspect14 import audit

def save(f,obj):write(f,json.loads(json.dumps(obj,default=serial,allow_nan=False)))
def pages(spec):
    # Optional indented list or unrolled list from a SW connector. No inferred quantities.
    rows=spec.get('bom',[])
    if not rows:
        need(not spec.get('balloons'),'balloons need BOM')
        return [spec]
    ids=[r['item'] for r in rows]
    need(len(set(ids))==len(ids) and set(spec.get('balloons',{}))<=set(ids),'duplicate ID or orphan balloon')
    levels=any('level' in row or 'description' in row for row in rows)
    if levels:
        previous=None if spec.get('page',1)>1 else 0
        for row in rows:
            level=row.get('level')
            need(type(level)==int and level>0 and (previous is None or level<=previous+1),'missing parent or invalid BOM level')
            previous=level
    spec=dict(spec,_levels=levels,_configs=any('configuration' in r for r in rows))
    if len(rows)<=19:return [spec]
    count=(len(rows)+18)//19
    need('page' not in spec and 'pages' not in spec,'cannot repaginate partial list')
    result=[]
    for i in range(count):
        group=rows[19*i:19*i+19];keys={r['item'] for r in group}
        result.append(dict(spec,page=i+1,pages=count,bom=group,
                       caption=spec.get('caption','PARTS LIST')+'    '+str(i+1)+' / '+str(count),
                       balloons={k:p for k,p in spec.get('balloons',{}).items() if k in keys}))
    return result

def cli():
    a=argparse.ArgumentParser(allow_abbrev=False)
    a.add_argument('source',type=Path)
    a.add_argument('--kind',choices=['offset','aligned','assembly','crop'],required=True)
    a.add_argument('--out',type=Path,required=True)
    a.add_argument('--spec',type=Path)
    a.add_argument('--dll',type=Path)
    a.add_argument('--base-only',action='store_true')
    a.add_argument('--model',type=Path,help='section comparison for a view crop')
    a.add_argument('--review',action='store_true',help=argparse.SUPPRESS)
    a.add_argument('--human-review',action='store_true',help='Also create human review checklists')
    a.add_argument('--claude',type=Path,help='Authorized Claude executable for this job only')
    args=a.parse_args()
    if (args.human_review or args.claude) and args.base_only:a.error('These options require native pages, omit --base-only')
    root=args.out;root.mkdir(parents=True,exist_ok=False)
    try:
        spec=strict_json(args.spec) if args.spec else dict(name='Review study',number='CNM-DRAFT')
        save(root/'intent.json',spec)
        if 'sw_bom' in spec:
            need('bom' not in spec and spec.get('scope') in ('top','parts'),'specify exactly one BOM scope')
            bomfile=args.spec.parent/spec.pop('sw_bom')
            bom=strict_json(bomfile);scope=spec.pop('scope')
            need(not bom.get('unresolved') and bom[scope],'resolve missing components')
            spec.update(bom=bom[scope],bom_basis=scope+' '+digest(bomfile))
        if args.kind=='crop':
            need('route' not in spec and 'view_name' in spec,'supply crop and view name')
            v=spec.pop('crop');proj=drawing(args.source,v)
            d=dict(stem=args.source.stem,proj=proj,crop=v,source_sha256=digest(args.source))
            if args.model:
                _,ss=load(args.model)
                path=sw_route(v['line_m'])
                d.update(model_sha256=digest(args.model),path=path,reference=witness(ss,path,v['axes'],proj))
                spec.setdefault('review',[]).append('ONE_WAY_SECTION_WITNESS')
        else:
            need(not args.model and 'crop' not in spec,'--model is for crop only')
            explicit=spec.pop('route',None)
            need(explicit is None or (args.kind!='assembly' and isinstance(explicit,dict) and explicit),'invalid explicit route')
            d=derive(args.source,args.kind,explicit)
        need(set(spec)<={'number','name','revision','page','pages','review','datums','gdt','bom','bom_basis','caption',
                        'balloons','note','legend','view_name'},'unknown spec field')
        save(root/'projection.json',d)
        results=[];witness=None
        for i,part in enumerate(pages(spec),1):
            out=root/('page-%02d'%i);out.mkdir()
            base=out/'input.dxf';expected=sheet(d,part,base)
            expected['baseline_sha256']=digest(base)
            save(out/'expected.json',expected)
            from outline_guard import model_witness,check_views
            geometry={'status':'UNVERIFIED','scope':'2D crop. No independent full projection.','certified':False}
            if args.kind!='crop':
                if not witness:witness=model_witness(args.source,d,expected)
                geometry=check_views(base,witness)
            save(out/'geometry-base.json',geometry)
            if geometry['status']=='HOLD':
                row=dict(status='HOLD',manual=expected['review'],issues=['OUTLINE_MISMATCH_BEFORE_EXPORT'])
            elif args.base_only:
                row=dict(status='BASE_ONLY',manual=expected['review'],issues=['NO_NATIVE_OBJECTS_OR_READBACK'])
            else:
                backend(base,out/'native',expected['native'],args.dll,human_review=args.human_review,claude=args.claude)
                need(digest(base)==expected['baseline_sha256'],'baseline modified')
                row=audit(base,expected,out/'native')
                row['dwg_sha256']=digest(out/'native/sheet.dwg')
                report=out/'native/review181/report.json'
                row['engineering_review']=read(report)['status'] if report.exists() else 'HOLD'
                if args.claude:
                    receipt=out/'native/review181/ai-session/result.json'
                    row['ai']=read(receipt)['ai']['status'] if receipt.exists() else 'INCOMPLETE'
                    if row['ai']!='REVIEW':
                        row['status']='HOLD';row['issues'].append('AI_REVIEW_HOLD')
                if witness:
                    geometry=check_views(out/'native/readback.dxf',witness)
                    save(out/'geometry-reopened.json',geometry)
                    if geometry['status']=='HOLD':
                        row['status']='HOLD';row['issues'].append('OUTLINE_MISMATCH_AFTER_EXPORT')
            row['geometry_status']=geometry['status']
            row['certified']=False
            save(out/'review.json',row);results.append(row)
        save(root/'review.json',results)
        print(json.dumps(results,ensure_ascii=True))
        return 1 if any(r['status']=='HOLD' for r in results) else 2
    except Exception as error:
        save(root/'hold.json',dict(status='HOLD',reason=str(error)))
        raise
if __name__=='__main__':sys.exit(cli())
