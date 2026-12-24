"""Draw new A3 review sheets from STEP, IFC or planar DXF. No model service or saved view library."""
from pathlib import Path
import sys,argparse,csv,json,traceback
from native14 import backend,digest,read
from draft_sources import derive,require
from draft_sheet import mechanical,architectural,prepared,explode,cards
from draft_check import check_page

def save(p,v):
    with Path(p).open('x',encoding='utf8') as fd:
        json.dump(v,fd,indent=1,ensure_ascii=False,allow_nan=False,default=lambda a:a.tolist())

def schedule(folder,meta,unit):
    rows=meta.get('all_axial_faces',[])
    if not rows:return
    f=25.4 if unit=='in' else 1.
    with (folder/'axes.csv').open('x',encoding='utf-8-sig',newline='') as stream:
        w=csv.writer(stream)
        w.writerow(['axis','unit','start X','start Y','start Z','end X','end Y','end Z','diameter','axis span','source face IDs'])
        for r in rows:
            w.writerow([r['axis'],unit,*[round(float(q)/f,7) for q in [*r['start_mm'],*r['end_mm'],r['diameter_mm'],r['span_mm']]],' '.join(map(str,r['faces']))])

def generate_pages(file,key,title,viewset,meta,third,cut_plane=None,whole=()):
    meta['extended']=True
    from detail151 import setup_pages,level_pages,exploded_page
    if meta['kind']!='machine':
        from construction151 import register,building_sheets
        records=register(file,meta,viewset)
        pages=architectural(key,title,viewset,meta)
        pages+=building_sheets(title,key,meta,viewset,records,len(pages)+1)
        from building152 import construction
        pages+=construction(file,key,title,meta,viewset,records,len(pages)+1)
    else:
        if meta['components']:
            pages=[mechanical(key,title,viewset,meta,third)]
            from assembly151 import assembly_info
            records=assembly_info(file,meta)
            pages+=explode(key,title,meta)
            pages.append(exploded_page(title,key,meta,records,len(pages)+1))
            records['kind']='assembly'
            from section152 import section_set,section_sheet
            pair=section_set(file,records,cut_plane,whole)
            records['cut']=pair[1]['proof']
            pages.append(section_sheet(title,key,meta,pair,len(pages)+1))
        else:
            from layout156 import front_page
            pages=[front_page(file,key,title,viewset,meta,third)]
            from machining151 import register,check_register
            records=register(file,meta)
            check_register(records)
            pages+=setup_pages(file,title,key,meta,records,len(pages)+1)
            pages+=level_pages(title,key,meta,records,len(pages)+1)
            from process152 import process_pages
            pages+=process_pages(file,key,title,meta,records,len(pages)+1)
    start=len(pages)+1
    if records['kind']=='part':
        import probe153 as gauge
        records['gauges']=gauge.axial(file,records,meta)
        pages+=gauge.report(key,title,meta,records['gauges'],start)
    elif records['kind']=='assembly':
        import clash153 as clash
        records['intrusions']=clash.pairs(file,records)
        pages+=clash.report(key,title,meta,records['intrusions'],start)
    else:
        from node153 import details
        pages+=details(file,key,title,meta,viewset,records,start)
        from layer153 import sheets
        pages+=sheets(file,key,title,meta,records,len(pages)+1)
    return pages,records

def run(file,folder,profile,title='DESIGN REVIEW',level=None,projection='auto',dll=None,cut_plane=None,whole=(),trades=(),basis=None):
    folder=Path(folder);folder.mkdir(exist_ok=False,parents=True)
    source=Path(file)
    status=dict(status='HOLD',profile=profile,certified=False,pages=[],native=dll is not None)
    try:
        mech=profile.endswith('-M')
        require(profile in cards and mech==(source.suffix.lower() in ['.step','.stp']),'PROFILE_SOURCE_MISMATCH')
        require(level is None or source.suffix.lower()=='.ifc','LEVEL_REQUIRES_IFC')
        require(projection in ['first','third','auto'] and (mech or projection=='auto'),'VIEW_METHOD')
        require(0<len(title)<=26 and all(c.isascii() and (c.isalnum() or c in ' ._-') for c in title),'SHORT_ASCII_TITLE')
        views,meta=derive(source,level)
        status.update(source_sha256=meta['sha256'],edition_hold=cards[profile]['hold'])
        third=None if projection=='auto' else projection=='third'
        viewset=[prepared(v) for v in views]
        require(meta.get('components') or (cut_plane is None and not whole),'ASSEMBLY_REQUIRED')
        pages,records=generate_pages(source,profile,title,viewset,meta,third,cut_plane,whole)
        from witness151 import witness
        seal=witness(source,meta,records)
        if 'forms' in records:
            from process152 import audit_forms
            seal['process']=audit_forms(records,seal)
        from secondary153 import secondary
        second=secondary(source,records)
        save(folder/'secondary.json',second)
        if second['kind']=='probe':
            require(all(t['stable'] for t in second['tests']),'UNSTABLE_SWEEP')
            status['partial_walls']=[t['key'] for t in second['tests'] if not t['full_at_sample']]
        elif second['kind']=='interior':
            require(all(t['verified'] for t in second['tests']),'NO_INTERIOR_WITNESS')
        require(not (basis or trades) or meta['kind']=='ifc','IFC_ONLY')
        if records['kind']=='part':
            from route154 import process,setup_pages
            records['process']=process(records,seal)
            pages+=setup_pages(profile,title,meta,records,len(pages)+1)
        elif records['kind']=='assembly':
            import fit154
            records['interfaces']=fit154.register(source,records)
            pages+=fit154.pages(profile,title,meta,records,len(pages)+1)
        else:
            import detail154,coord154
            if meta['kind']=='ifc':
                trade,obj=coord154.inspect([source,*trades],read(basis) if basis else None)
                records['coordination']=trade
                pages+=detail154.survey(profile,title,meta,trade,obj,len(pages)+1)
            pages+=detail154.add(profile,title,meta,records,len(pages)+1)
        if records['kind']=='part':
            from layout156 import feature_pages,stamp
            pages+=feature_pages(profile,title,meta,len(pages)+1)
            for page in pages:stamp(page)
            status['version']='1.5.6-local'
        save(folder/'source.json',meta);save(folder/'register.json',records)
        save(folder/'witness.json',seal)
        schedule(folder,meta,pages[0].unit)
        if meta.get('components'):
            master=[(r['item'],r['source_index']) for r in pages[0].items]
            gallery=[(r['item'],r['source_index']) for page in pages[1:] if page.kind=='BODY DETAILS' for r in page.items]
            exploded=[(r['item'],r['code']) for page in pages if page.kind=='EXPLODED INDEX' for r in page.items]
            require(master==gallery and len(set(master))==meta['solid_count'],'BODY_MAPPING')
            require(exploded==[(r['item'],r['code']) for r in records['occurrences']],'EXPLODED_MAPPING')
        for i,page in enumerate(pages,1):
            out=folder/str(i)
            plan=page.build(out)
            save(out/'proof.json',plan)
            proof=read(out/'proof.json')
            check=dict(initial=check_page(out,proof,native=False))
            if dll:
                backend(out/'draft.dxf',out/'native',plan['native'],dll)
                check['native']=check_page(out/'native',proof,native=True)
                check['dwg_hash']=digest(out/'native/sheet.dwg')
                check['pdf_hash']=digest(out/'native/sheet.pdf')
            save(out/'checks.json',check)
            status['pages'].append(dict(page=i,mode=page.kind,views=len(page.views),drawing_entities=check['initial']['total'],
                                       dimensions=check['initial']['dimensions']))
        from proof151 import mapping
        from verify154 import verify
        reg=read(folder/'register.json')
        save(folder/'coverage.json',verify(reg,[read(folder/str(i+1)/'proof.json') for i in range(len(pages))],read(folder/'witness.json')))
        mapping(folder,reg)
        if 'coordination' in records:
            require([t['sha256'] for t in records['coordination']['files']]==[digest(x) for x in [source,*trades]],'TRADE_CHANGED')
        require(digest(source)==status['source_sha256'],'SOURCE_CHANGED')
        if records['kind']=='part':
            require(projection!='auto','EXPLICIT_PROJECTION_REQUIRED')
            if dll:
                from audit156 import review
                save(folder/'audit.json',review(source,folder,profile,projection))
            else:
                status.update(status='DRAFT_ONLY',review=['Independent native readback required'])
        status.update(status='NATIVE_REVIEW' if dll else ('DRAFT_ONLY' if records['kind']=='part' else 'DXF_REVIEW'),review=['Confirm functional datums, tolerances, units and surface finish' if mech else 'Confirm level, grid, elevation and opening schedule','Project-specific edition and approval required'])
    except Exception as e:
        status.update(status='HOLD',reason=str(e)[:500],error=type(e).__name__)
    save(folder/'status.json',status)
    return status

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('--out',required=True,type=Path)
    cli.add_argument('--profile',choices=sorted(cards),required=True)
    cli.add_argument('--title',default='DESIGN REVIEW')
    cli.add_argument('--cut-z-mm',type=float)
    cli.add_argument('--projection',choices=['first','third','auto'],default='auto')
    cli.add_argument('--dll',type=Path,help='AutoCAD 2024 CadReview14.dll for native tables, DWGs and plotted verification')
    cli.add_argument('--assembly-plane',nargs=2,metavar=('NORMAL','MM'))
    cli.add_argument('--whole-body',type=int,action='append',default=[])
    cli.add_argument('--trade',type=Path,action='append',default=[],help='Coordinated same-frame IFC file')
    cli.add_argument('--basis',type=Path,help='Project seam specification JSON')
    a=cli.parse_args()
    plane=dict(normal=a.assembly_plane[0].upper(),mm=float(a.assembly_plane[1])) if a.assembly_plane else None
    r=run(a.source,a.out,a.profile,a.title,a.cut_z_mm,a.projection,a.dll,plane,a.whole_body,a.trade,a.basis)
    print(r['status'],len(r['pages']),r.get('reason',''))
    return 1 if r['status']=='HOLD' else 2
if __name__=='__main__':sys.exit(main())
