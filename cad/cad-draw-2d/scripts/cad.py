"""Local drawing interchange + independent readback. No model client, network or scripting fields."""
import argparse, collections, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
import ezdxf
from ezdxf import units
from display import block_texts,check_style,matches
from project import MM, load, inspect
UNITS={'mm':units.MM,'cm':units.CM,'m':units.M,'in':units.IN,'ft':units.FT}
DEFAULT={'outline':[7,.50,'Continuous'],'fine':[7,.25,'Continuous'],'center':[2,.25,'CENTER'],'hidden':[3,.25,'HIDDEN'],'dim':[1,.25,'Continuous'],'text':[7,.25,'Continuous'],'hatch':[8,.25,'Continuous']}
FIELDS={'line':'p q','circle':'center radius','arc':'center radius start end','polyline':'points closed','ellipse':'center major ratio','spline':'points','hatch':'points pitch angle','text':'p value height angle','linear':'p q base angle','diameter':'center radius angle'}
OPT={'angle','height','closed'}
def need(x,why):
    if not x:raise ValueError(why)
def num(v):
    need(type(v) in (float,int) and abs(v)<=1e10 and math.isfinite(v),'finite number required')
    return float(v)
def positive(v):
    x=num(v);need(x>0,'positive number required');return x
def pt(a):
    need(isinstance(a,list) and len(a)==2,'2D point required');return [num(x) for x in a]
def norm(v):return math.hypot(*v)
def delta(a,b):return [x-y for x,y in zip(a,b)]
def boundary(P):
    n=len(P);need(3<=n<=1500,'polygon vertex count')
    def area(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    need(abs(sum(area(P[0],P[i],P[(i+1)%n]) for i in range(n)))>1e-12,'zero area')
    for i,a in enumerate(P):
        b=P[(i+1)%n];c=P[i-1]
        if abs(area(c,a,b))<1e-12:
            need(sum(x*y for x,y in zip(delta(c,a),delta(b,a)))<=0,'backtracking polygon')
        for j in range(i+2,n):
            if i==0 and j==n-1:continue
            c,d=P[j],P[(j+1)%n]
            if any(max(a[t],b[t])<min(c[t],d[t]) or max(c[t],d[t])<min(a[t],b[t]) for t in [0,1]):continue
            need(area(a,b,c)*area(a,b,d)>0 or area(c,d,a)*area(c,d,b)>0,'intersecting polygon')
def prepare(data):
    need(isinstance(data,dict) and 'project' in data,'project required')
    need(set(data)<={'project','layers','entities','checks','outline_checks'},'unexpected job fields')
    p=data['project'];pre=inspect(p,data)
    need(not pre['errors'],','.join(pre['errors']))
    u=pre['unit'];out=pre['output_unit'];factor=float(MM[u]/MM[out]);pre['unit_factor']=factor
    # Scale changes paper-sized annotations only, never part coordinates.
    cn=pre.get('cn',{}).get('layout')
    if cn:
        import cn_mechanical as cnm
        paper=cnm.model_paper(p,float(MM[out]))
    else:
        a,b=map(int,p['scale'].split(':'));paper=b/a/float(MM[out])
    prec=p.get('decimals',3 if out in ('in','ft','m') else 2)
    need(type(prec)==int and 0<=prec<=8,'decimals 0..8')
    if p.get('display_unit',out)!=out:pre['review'].append('DISPLAY_NOT_APPLIED:decimal '+out)
    if pre['review']:pre['status']='REVIEW'
    layers={**(cn['styles'] if cn else DEFAULT),**data.get('layers',{})}
    need(len(layers)<300 and len(set(k.casefold() for k in layers))==len(layers),'layer collision')
    for k,v in layers.items():
        need(re.fullmatch(r'[\w.-]{1,80}',k) and k.casefold() not in ('0','defpoints'),'layer name')
        need(isinstance(v,list) and len(v)==3,'layer [ACI,width_mm,linetype]')
        color,w,t=v
        need(type(color)==int and 1<=color<=255 and t in (['Continuous','CENTER','HIDDEN']+(['CN_HIDDEN','CN_CENTER','CN_PHANTOM'] if cn else [])),'layer style')
        need(round(positive(w)*100,6) in (5,9,13,15,18,20,25,30,35,40,50,53,60,70,80,90,100,106,120,140,158,200,211),'unsupported lineweight')
    ents=data.get('entities')
    need(isinstance(ents,list) and 0<len(ents)<=50000,'1..50000 entities required')
    byid={}
    for raw in ents:
        need(isinstance(raw,dict),'entity object required')
        k=raw.get('type');oid=raw.get('id')
        need(isinstance(oid,str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,64}',oid) and oid not in byid,'unique ASCII entity id')
        need(isinstance(k,str) and k in FIELDS,oid+' unsupported entity')
        keys=set(FIELDS[k].split());extra=set(raw)-keys-{'id','type','layer'}
        if k=='linear' and 'diameter_symbol' in raw:
            need(type(raw['diameter_symbol']) is bool,'diameter_symbol must be boolean')
            extra.discard('diameter_symbol')
        if cn and k=='hatch':extra.discard('islands')
        need(not extra and keys-OPT<=set(raw),oid+' missing or unexpected fields '+str(extra))
        layer=raw.get('layer','dim' if k in ['diameter','linear'] else k if k in ['text','hatch'] else 'outline')
        if cn:layer=cnm.layer(raw,p,cn,float(MM[u]))
        need(layer in layers,oid+' undefined layer')
        e=dict(id=oid,type=k,layer=layer)
        if k=='linear' and raw.get('diameter_symbol'):
            pre.setdefault('diameter_views',[]).append(oid)
        for field in keys:
            if field in ('p','q','base','center','major'):
                e[field]=[v*factor for v in pt(raw[field])]
            elif field in ('radius','pitch'):e[field]=positive(raw[field])*factor
            elif field=='points':
                pts=raw[field];need(isinstance(pts,list) and 2<=len(pts)<=10000,'vertex count')
                e[field]=[[x*factor for x in pt(z)] for z in pts]
            elif field=='height':e[field]=positive(raw[field])*factor if field in raw else (cnm.plotted_height(cn,raw['value']) if cn else 2.5)*paper
            elif field=='closed':
                e[field]=raw.get(field,False);need(type(e[field])==bool,'closed must be boolean')
            elif field=='value':
                v=raw[field];need(isinstance(v,str) and v.strip() and len(v)<=240 and all(x.isprintable() for x in v) and '%<' not in v and '%%' not in v,'literal single line text only')
                e[field]=v
            elif field=='ratio':
                e[field]=positive(raw[field]);need(e[field]<=1,'ellipse ratio')
            else:e[field]=num(raw.get(field,45 if k in ('diameter','hatch') else 0))%360
        if 'points' in e:
            P=e['points']
            if k=='hatch' or e.get('closed'):
                if P[-1]==P[0]:P.pop()
                boundary(P)
            need(all(math.dist(a,b)>1e-9 for a,b in zip(P,P[1:])),oid+' repeated vertex')
            if k=='spline':need(3<=len(P)<=2000,'spline fit points')
        if k in ('line','linear'):need(math.dist(e['p'],e['q'])>1e-9,oid+' zero length')
        if k=='arc':need(e['start']!=e['end'],'use circle for full arc')
        if k=='ellipse':need(norm(e['major'])>0,'ellipse axis')
        if k=='linear':
            ang=math.radians(e['angle']);v=delta(e['p'],e['q'])
            e['measure']=abs(v[0]*math.cos(ang)+v[1]*math.sin(ang))
            need(e['measure']>1e-9,'zero dimension')
        if k=='diameter':e['measure']=e['radius']*2
        if k=='hatch' and raw.get('islands'):
            e['islands']=[]
            for loop in raw['islands']:
                pts=[[v*factor for v in pt(t)] for t in loop]
                if pts[0]==pts[-1]:pts.pop()
                boundary(pts)
                e['islands'].append(pts)
        byid[oid]=e
    if cn:
        from cn_draw import frame
        frame(byid,p,cn,paper,factor)
    return pre,byid,layers,paper,prec
def render(job,filename):
    pre,E,L,paper,dec=prepare(job)
    doc=ezdxf.new('R2013',setup=True,units=UNITS[pre['output_unit']]);m=doc.modelspace()
    doc.appids.add('CAD2D');doc.header['$LTSCALE']=paper
    if 'HIDDEN' not in doc.linetypes:doc.linetypes.add('HIDDEN',pattern=[6.,4.,-2.],description='Hidden')
    cn=pre.get('cn',{}).get('layout')
    if cn:
        from cn_mechanical import patterns
        for name,pat in patterns(cn['line_mm'][1]).items():doc.linetypes.add(name,pattern=pat,description='CN-M '+name)
    for name,(col,w,typ) in L.items():
        doc.layers.add(name,color=col,linetype=typ,lineweight=round(w*100))
    dim={'dimtxt':2.5*paper,'dimasz':2.5*paper,'dimexo':.8*paper,'dimexe':1.25*paper,'dimgap':.75*paper,'dimlfac':1.,'dimdec':dec,'dimdsep':ord(job['project'].get('decimal_mark','.')),'dimscale':1.,'dimlunit':2}
    if job['project'].get('purpose')=='Mechanical A3 review' and not cn:
        doc.dimstyles.get('EZDXF').dxf.dimblk=''
    if cn:
        for ref,style in [('EZDXF','CNM_LINEAR'),('EZ_RADIUS','CNM_DIAMETER')]:
            ds=doc.dimstyles.duplicate_entry(ref,style)
            ds.dxf.dimblk=''
            ds.dxf.dimlfac=1.
            ds.dxf.dimtxt=cn['latin_mm']*paper
            ds.dxf.dimasz=cn['latin_mm']*paper
        dim.update(dimtxt=cn['latin_mm']*paper,dimasz=cn['latin_mm']*paper,
                   dimclrd=256,dimclre=256,dimclrt=256,dimlwd=-1,dimlwe=-1)
    for uid,e in E.items():
        k=e['type'];attrs={'layer':e['layer']}
        if k=='line':obj=m.add_line(e['p'],e['q'],dxfattribs=attrs)
        elif k=='circle':obj=m.add_circle(e['center'],e['radius'],dxfattribs=attrs)
        elif k=='arc':obj=m.add_arc(e['center'],e['radius'],e['start'],e['end'],dxfattribs=attrs)
        elif k=='ellipse':obj=m.add_ellipse(e['center'],e['major'],e['ratio'],dxfattribs=attrs)
        elif k=='polyline':obj=m.add_lwpolyline(e['points'],close=e['closed'],dxfattribs=attrs)
        elif k=='spline':obj=m.add_spline(e['points'],dxfattribs=attrs)
        elif k=='text':obj=m.add_text(e['value'],height=e['height'],rotation=e['angle'],dxfattribs=attrs).set_placement(e['p'])
        elif k=='hatch':
            obj=m.add_hatch(color=256,dxfattribs=attrs)
            obj.set_pattern_fill('CAD2D',color=256,angle=0,scale=1,definition=[(e['angle'],(0,0),(-math.sin(math.radians(e['angle']))*e['pitch'],math.cos(math.radians(e['angle']))*e['pitch']),[])])
            obj.paths.add_polyline_path(e['points'],is_closed=True)
            if e.get('islands'):obj.dxf.hatch_style=0
            for hole in e.get('islands',[]):obj.paths.add_polyline_path(hole,is_closed=True,flags=0)
        else:
            if k=='linear':
                d=m.add_linear_dim(base=e['base'],p1=e['p'],p2=e['q'],angle=e['angle'],text='%%c<>' if uid in pre.get('diameter_views',[]) else '<>',dimstyle='CNM_LINEAR' if cn else 'EZDXF',override=dim.copy(),dxfattribs=attrs)
            else:
                marker=pre.get('cn',{}).get('dimension_prefixes',{}).get(uid,'<>')
                ext=job['project'].get('cn',{}).get('leaders_mm',{}).get(uid) if cn else None
                location=None
                if ext is not None:
                    theta=math.radians(e['angle']);dist=e['radius']+ext*paper
                    location=[a+dist*b for a,b in zip(e['center'],(math.cos(theta),math.sin(theta)))]
                d=m.add_diameter_dim(center=e['center'],radius=e['radius'],angle=e['angle'],location=location,text=marker,dimstyle='CNM_DIAMETER' if cn else 'EZ_RADIUS',override=dim.copy(),dxfattribs=attrs)
            d.render();obj=d.dimension
        obj.set_xdata('CAD2D',[(1000,uid)])
    doc.saveas(filename)
    return pre

def xy(v):return [float(v[0]),float(v[1])]
def recover(obj,marker='<>'):
    d=obj.dxf;k=obj.dxftype();r={'type':k.lower(),'layer':d.layer}
    if k=='LINE':r.update(p=xy(d.start),q=xy(d.end))
    elif k in ('CIRCLE','ARC'):
        r.update(center=xy(d.center),radius=d.radius)
        if k=='ARC':r.update(start=d.start_angle%360,end=d.end_angle%360)
    elif k=='LWPOLYLINE':
        need(not obj.has_arc and not d.const_width,'unexpected bulge/width')
        r.update(type='polyline',points=[xy(x) for x in obj.get_points('xy')],closed=obj.closed)
    elif k=='SPLINE':r['points']=[xy(x) for x in obj.fit_points]
    elif k=='ELLIPSE':r.update(center=xy(d.center),major=xy(d.major_axis),ratio=d.ratio)
    elif k=='HATCH':
        need(len(obj.paths)>0 and all(getattr(p,'is_closed',False) and not p.has_bulge() for p in obj.paths) and obj.pattern,'unsupported hatch')
        if len(obj.paths)>1:
            r['islands']=[]
            for h in list(obj.paths)[1:]:
                hp=[xy(z) for z in h.vertices]
                if hp[-1]==hp[0]:hp.pop()
                r['islands'].append(hp)
            if obj.dxf.hatch_style!=0:raise ValueError('CN_ISLAND_STYLE')
        pts=[xy(p) for p in obj.paths[0].vertices]
        if pts[-1]==pts[0]:pts.pop()
        line=obj.pattern.lines[0]
        r.update(points=pts,pitch=norm(xy(line.offset)),angle=line.angle%360)
    elif k=='TEXT':r.update(p=xy(d.insert),value=d.text,height=d.height,angle=d.rotation%360)
    elif k=='DIMENSION':
        need(d.text==marker or (marker=='<>' and d.text==''),'overridden dimension text')
        val=obj.get_measurement()
        if d.dimtype&15==3:
            p,q=xy(d.defpoint),xy(d.defpoint4)
            r.update(type='diameter',center=[(x+y)/2 for x,y in zip(p,q)],radius=val/2,angle=math.degrees(math.atan2(p[1]-q[1],p[0]-q[0]))%180,measure=val)
        elif d.dimtype&15==0:
            r.update(type='linear',p=xy(d.defpoint2),q=xy(d.defpoint3),base=xy(d.defpoint),angle=d.angle%360,measure=val)
    return r
def same(a,b,eps):
    if isinstance(a,list):
        return isinstance(b,list) and len(a)==len(b) and all(same(x,y,eps) for x,y in zip(a,b))
    if type(a) in (float,int) and type(b) in (float,int):return math.isclose(a,b,abs_tol=eps,rel_tol=1.e-12)
    return a==b
def audit(job,filename):
    pre,E,L,paper,precision=prepare(job)
    cn=pre.get('cn',{}).get('layout')
    doc=ezdxf.readfile(filename)
    issues=[];seen={};handles={}
    u=pre['output_unit'];eps=.000001/float(MM[u])
    if doc.units!=UNITS[u]:issues.append('UNITS')
    for name,(c,w,t) in L.items():
        if t not in doc.linetypes:issues.append('NO_LINETYPE:'+t)
        if name not in doc.layers:issues.append('NO_LAYER:'+name);continue
        target=doc.layers.get(name).dxf
        if (target.color,target.lineweight,target.linetype.casefold())!=(c,round(w*100),t.casefold()):issues.append('LAYER_STYLE:'+name)
    if cn:
        from cn_draw import inspect_doc
        inspect_doc(doc,job['project'],cn,paper,issues)
    for obj in doc.modelspace():
        if not obj.has_xdata('CAD2D'):
            issues.append('UNTAGGED:'+obj.dxf.handle);continue
        uid=obj.get_xdata('CAD2D')[0].value
        if uid not in E or uid in handles:issues.append('UNEXPECTED:'+str(uid));continue
        exp=E[uid];handles[uid]=obj.dxf.handle
        try:
            is_view_dia=uid in pre.get('diameter_views',[])
            act=recover(obj,'%%c<>' if is_view_dia else pre.get('cn',{}).get('dimension_prefixes',{}).get(uid,'<>'))
            if act.get('type')!=exp['type']:issues.append('TYPE:'+uid);continue
            if 'islands' in act and 'islands' not in exp:issues.append('UNEXPECTED_ISLAND:'+uid)
            if cn and abs(obj.dxf.ltscale-1)>1.e-7:issues.append('CN_LTSCALE:'+uid)
            seen[uid]=act
            if obj.dxftype()=='DIMENSION':
                ov=obj.override()
                separator=job['project'].get('decimal_mark','.')
                marker=pre.get('cn',{}).get('dimension_prefixes',{}).get(uid,'<>')
                if not matches(block_texts(obj),exp['measure'],precision,separator,marker.removesuffix('<>'),is_view_dia or exp['type']=='diameter',bool((ov.get('dimzin') or 0)&4)):
                    issues.append('DIM_TEXT:'+uid)
                if cn:
                    for key in ('dimtxt','dimasz'):
                        if not math.isclose(ov.get(key) or 0,cn['latin_mm']*paper,abs_tol=eps):issues.append('CN_'+key.upper()+':'+uid)
                    if (ov.get('dimblk') or '').upper() not in ('','_CLOSEDFILLED','CLOSEDFILLED') or ov.get('dimtsz') or ov.get('dimsah'):issues.append('CN_ARROW:'+uid)
                    if (ov.get('dimscale') or 0)!=1:issues.append('CN_DIMSCALE:'+uid)
                if not check_style(obj,precision,separator):
                    issues.append('DISPLAY_STYLE:'+uid)
            if obj.dxftype()=='SPLINE' and obj.dxf.degree!=3:issues.append('SPLINE_DEGREE:'+uid)
            if obj.dxftype()=='ELLIPSE' and (abs(obj.dxf.start_param)>1e-8 or abs(obj.dxf.end_param-math.tau)>1e-8):
                issues.append('ELLIPSE_TRIM:'+uid)
            if obj.dxftype()=='HATCH' and (len(obj.pattern.lines)!=1 or obj.paths[0].has_bulge()):
                issues.append('HATCH_PATH:'+uid)
            if obj.dxf.color!=256 or obj.dxf.lineweight!=-1 or obj.dxf.linetype.upper()!='BYLAYER':issues.append('STYLE_OVERRIDE:'+uid)
            for key,v in exp.items():
                if key=='id':continue
                got=act.get(key)
                if key=='base' and isinstance(got,list):
                    angle=math.radians(exp['angle'])
                    x,y=delta(got,v)
                    if abs(-x*math.sin(angle)+y*math.cos(angle))<=eps:continue
                if key in ('angle','start','end') and got is not None:
                    period=180 if exp['type']=='diameter' else 360
                    if abs((v-got+period/2)%period-period/2)<1e-7:continue
                if not same(v,got,eps if key!='ratio' else 1e-9):issues.append(uid+':'+key)
        except (ValueError,IndexError,AttributeError,TypeError) as problem:issues.append(uid+':'+str(problem))
    issues+=['MISSING:'+x for x in E.keys()-handles.keys()]
    results=[]
    for c in job.get('checks',[]):
        need(isinstance(c,dict),'check object required')
        op=c.get('op')
        if op=='count':
            need(set(c)=={'op','type','expected'} and c['type'] in FIELDS and type(c['expected'])==int,'count check')
            val=sum(z['type']==c['type'] for z in seen.values());target=c['expected'];tol=0
        else:
            need(op in ('diameter','distance','length','measure','clearance'),'check operation')
            need(set(c)=={'op','ids','mm','tolerance_mm'},'unexpected check fields')
            ids=c['ids'];need(isinstance(ids,list) and len(ids)==(2 if op in ('distance','clearance') else 1) and all(i in E for i in ids),'check ids')
            if not all(i in seen for i in ids):issues.append('CHECK_WITHOUT_TARGET:'+op);continue
            z=seen[ids[0]]
            if op=='diameter':val=2*z['radius']
            elif op=='length':val=math.dist(z['p'],z['q'])
            elif op=='measure':val=z['measure']
            else:
                other=seen[ids[1]];val=math.dist(z['center'],other['center'])
                if op=='clearance':val-=z['radius']+other['radius']
            val*=float(MM[u]);target=num(c['mm']);tol=num(c['tolerance_mm']);need(tol>=0,'negative tolerance')
        ok=abs(val-target)<=tol+1e-9
        results.append(dict(check=c,actual=val,passed=ok))
        if not ok:issues.append('REQUIREMENT:'+op)
    geometry={'status':'UNVERIFIED','scope':'File readback only. No independent geometry evidence.','certified':False}
    if 'outline_checks' in job:
        witnesses=job['outline_checks']
        need(isinstance(witnesses,list) and 0<len(witnesses)<=64,'supply one or more independent outline checks')
        try:
            from outline_guard import check_window
            compared=[check_window(doc,w) for w in witnesses]
            for j,w in enumerate(compared):
                if w['missing_groups']:issues.append('OUTLINE_MISSING:'+str(j))
                if w['extra_groups']:issues.append('OUTLINE_EXTRA:'+str(j))
            geometry=dict(status='MATCHED_SCOPE' if all(w['passed'] for w in compared) else 'HOLD',checks=compared,certified=False)
        except (ImportError,ValueError,TypeError,RuntimeError,KeyError,AttributeError,IndexError,ArithmeticError) as exc:
            geometry=dict(status='HOLD',reason=str(exc),certified=False)
            issues.append('OUTLINE_EVIDENCE_ERROR')
    return dict(geometry=geometry,unit=u,types=dict(collections.Counter(z['type'] for z in seen.values())),issues=issues,checks=results,handles=handles,status='DIFFERENCE' if issues else 'ROUNDTRIP_OK')
def acad(src,dest,exe=None):
    exe=exe or os.getenv('AUTOCAD_CORE') or shutil.which('accoreconsole.exe')
    if not exe and os.name=='nt':
        candidates=sorted((Path(os.environ['ProgramFiles'])/'Autodesk').glob('AutoCAD 20*/accoreconsole.exe'))
        if len(candidates)==1:exe=candidates[0]
    need(exe and Path(exe).is_file(),'set AUTOCAD_CORE to the installed AutoCAD Core Console executable')
    exe=Path(exe).resolve()
    need(not dest.exists() and {src.suffix.lower(),dest.suffix.lower()}=={'.dwg','.dxf'},'invalid conversion or existing file')
    with tempfile.TemporaryDirectory(prefix='CadDraw2D-',ignore_cleanup_errors=True) as t:
        folder=Path(t);inputfile=folder/('source'+src.suffix.lower());shutil.copyfile(src,inputfile)
        temp=folder/('result'+dest.suffix.lower())
        ops=['(setvar "FILEDIA" 0)','(setvar "EXPERT" 0)']
        if temp.suffix=='.dwg':ops+=['_.ZOOM','_E','_.SAVEAS','2018','(strcat (getvar "DWGPREFIX") "'+temp.name+'")']
        else:ops+=['_.DXFOUT','(strcat (getvar "DWGPREFIX") "'+temp.name+'")','16']
        ops+=['_.QUIT','_Y','']
        script=folder/'export.scr';script.write_text('\n'.join(ops),encoding='ascii')
        proc=subprocess.run([str(exe),'/i',str(inputfile),'/s',str(script),'/l','en-US','/isolate','Portable2D',str(folder/'sandbox')],cwd=t,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=140,creationflags=0x08000000 if os.name=='nt' else 0)
        need(not proc.returncode and temp.is_file() and temp.stat().st_size>50,'CAD conversion failed '+str(proc.returncode)+' '+proc.stdout.decode('utf-16le','replace')[-450:])
        with temp.open('rb') as a,dest.open('xb') as b:shutil.copyfileobj(a,b)
def write(path,data):
    with path.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
def process(job,dest,dwg=False,exe=None,*,human_review=False,claude=None):
    pre,E,*_=prepare(job)
    for c in job.get('checks',[]):
        need(isinstance(c,dict) and c.get('op') in ('count','diameter','distance','length','measure','clearance'),'check type')
        if c['op']!='count':need(all(key in E for key in c.get('ids',[])),'unknown check target')
    dest.mkdir(parents=True,exist_ok=False)
    write(dest/'job.json',job)
    target=dest/'drawing.dxf';render(job,target)
    checks={'preflight':pre,'dxf':audit(job,target),'certified':False}
    from draftguard180 import observe
    checks['draft_observation']=observe(target,phase='draft',limit=6)
    if dwg and not checks['dxf']['issues'] and checks['draft_observation']['status']!='HOLD':
        acad(target,dest/'drawing.dwg',exe)
        acad(dest/'drawing.dwg',dest/'readback.dxf',exe)
        checks['dwg']=audit(job,dest/'readback.dxf')
        checks['native_observation']=observe(dest/'readback.dxf',phase='final',baseline=target,limit=6)
    issues=any(x.get('issues') for x in checks.values() if isinstance(x,dict))
    issues=issues or any(checks.get(n,{}).get('status')=='HOLD' for n in ('draft_observation','native_observation'))
    checks['status']='DIFFERENCE' if issues else 'REVIEW' if pre['review'] else 'ROUNDTRIP_OK'
    checks['geometry_status']=checks.get('dwg',checks['dxf'])['geometry']['status']
    checks['release']='HOLD' if issues else 'REVIEW'
    checks['sha256']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in dest.iterdir() if f.is_file()}
    from review181 import handoff
    checks['engineering_review']=handoff(dest/'review181',human_review=human_review,claude=claude,
        dxf=dest/('readback.dxf' if 'dwg' in checks else 'drawing.dxf'),
        dwg=dest/'drawing.dwg' if 'dwg' in checks else None)
    if checks['engineering_review']['status']=='HOLD':checks['release']='HOLD'
    write(dest/'audit.json',checks)
    return checks
def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument('job',type=Path)
    action=p.add_mutually_exclusive_group(required=True)
    action.add_argument('--out',type=Path);action.add_argument('--verify',type=Path)
    p.add_argument('--dwg',action='store_true');p.add_argument('--acad')
    p.add_argument('--review',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--human-review',action='store_true',help='Also create a human review checklist for this job')
    p.add_argument('--claude',type=Path,help='Authorized Claude executable for this job only')
    a=p.parse_args()
    if a.verify and (a.review or a.human_review or a.claude):p.error('Use review.py review for an existing file.')
    job=load(a.job)
    if a.verify:
        if a.verify.suffix.lower()=='.dwg':
            with tempfile.TemporaryDirectory() as t:
                cf=Path(t)/'readback.dxf';acad(a.verify,cf,a.acad)
                res=audit(job,cf)
        else:res=audit(job,a.verify)
        print(json.dumps(res,ensure_ascii=False,allow_nan=False))
    else:
        res=process(job,a.out,a.dwg,a.acad,human_review=a.human_review,claude=a.claude)
        print(a.out/'audit.json',res['status'],'geometry='+res['geometry_status'],'release='+res['release'],'engineering_review='+res['engineering_review']['status'])
        if res['engineering_review'].get('ai') in ('HOLD','INCOMPLETE') and res['status']!='DIFFERENCE':return 2
    return {'ROUNDTRIP_OK':0,'REVIEW':2,'DIFFERENCE':3}[res['status']]
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError,ArithmeticError,OSError,ezdxf.DXFError,subprocess.SubprocessError) as e:sys.exit('CAD input or backend error: '+str(e))
