"""Observe removed sections from solid/plane intersection, DXF, text and printed ink.
No imports from the section writer. Only for the reviewed horizontal XY slot crops.
"""
from pathlib import Path
from collections import Counter
import math,io,subprocess
import ezdxf
import numpy as np
from PIL import Image
import shapely as sh
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.gp import gp_Pln,gp_Pnt,gp_Dir
from derive14 import load,g
from draft_sources import require
from draft_check import linepath,check_page,visible
from intent_marks import dims
from native14 import digest,read
from legibility157 import analyze
from coverage163 import inventory
from borecheck162 import dimension_clearance

def _planes(step,groups):
    # Independent design evidence is the face selection and the original STEP.
    _,solids=load(step);require(len(solids)==1,'SLOT_SINGLE_BODY')
    body=solids[0];faces=list(g.sub(body,g.TopAbs_FACE,g.TopoDS.Face))
    supplied=[n for ends in groups for side in ends for n in side]
    split=set()
    for f in inventory(step)['faces']:
        partners=f.get('slot_partners',[])
        if len(partners)>1:split.update([f['face'],*partners])
    require(set(supplied)==split and len(set(supplied))==len(supplied),'SLOT_FACE_SET')
    cuts=[]
    for left,right in groups:
        endpoints=[];radii=[];lo=[];hi=[]
        for ids in (left,right):
            pts=[]
            for index in ids:
                ad=g.BRepAdaptor_Surface(faces[index-1]);c=ad.Cylinder()
                require(abs(c.Axis().Direction().Z())>.999999999,'AXIS')
                pts.append(c.Location().Coord()[:2]);radii.append(c.Radius())
                bounds=g.bbox(faces[index-1]);lo.append(bounds[2]);hi.append(bounds[5])
            require(len(pts)>0 and np.max(np.ptp(pts,axis=0))<1.e-6,'END_CENTRE')
            endpoints.append(np.mean(pts,0))
        a,b=endpoints;radius=float(min(radii))
        require(np.ptp(radii)<1.e-6 and abs(a[1]-b[1])<1.e-6 and b[0]>a[0],'END_SIZE')
        z=(max(lo)+min(hi))/2
        require(max(lo)<z<min(hi),'NO_SHARED_ELEVATION')
        margin=.75 if len(groups)==2 else 1.1
        rectangle=sh.box(a[0]-radius-margin,a[1]-radius-1.1,b[0]+radius+margin,b[1]+radius+1.1)
        op=BRepAlgoAPI_Section(body,gp_Pln(gp_Pnt(0,0,z),gp_Dir(0,0,1)),True)
        require(op.IsDone(),'SLOT_CUT')
        strokes=[]
        for edge in g.sub(op.Shape(),g.TopAbs_EDGE,g.TopoDS.Edge):
            bounds=g.bbox(edge)
            if bounds[3]<rectangle.bounds[0] or bounds[0]>rectangle.bounds[2] or bounds[4]<rectangle.bounds[1] or bounds[1]>rectangle.bounds[3]:continue
            c=g.BRepAdaptor_Curve(edge)
            u,v=c.FirstParameter(),c.LastParameter()
            count=2 if c.GetType()==g.GeomAbs_Line else 501
            path=sh.LineString([c.Value(float(t)).Coord()[:2] for t in np.linspace(u,v,count)])
            trim=path.intersection(rectangle)
            if trim.length>1.e-6:strokes.append(trim)
        require(strokes,'NO_SLOT')
        outline=sh.union_all(strokes)
        void=sh.LineString([a,b]).buffer(radius,quad_segs=256)
        require(outline.hausdorff_distance(void.boundary)<.00015 and abs(outline.length-void.length)<.001,'NOT_A_SLOT')
        cuts.append(dict(a=a,b=b,level=z,r=radius,section=outline,material=rectangle.difference(void),
                         faces=[left,right],pitch=float(b[0]-a[0])))
    return cuts

def _actual_page(doc,cuts,profile,sha):
    s=.125 if len(cuts)==2 else .2
    require(doc.units==4 and abs(doc.header['$LTSCALE']-s)<1.e-7,'SLOT_UNITS')
    def label(z):
        raw=f'{z:.6f}'.rstrip('0').rstrip('.')
        return raw.replace('.',',') if profile=='DE-M' else raw
    entities=list(doc.modelspace())
    require(all(visible(doc,e) for e in entities),'HIDDEN')
    words=Counter(e.dxf.text for e in entities if e.dxftype()=='TEXT')
    require('REV   1.6.3' in words and 'HOLD' in words and
            'DEPTH AND OPENINGS UNRESOLVED   /   ORIGINAL ON HOLD' in words and
            any(sha[:12].upper() in text for text in words) and profile+'   /   01' in words,'SLOT_REVIEW')
    ref=[];expected=[];results=[]
    hatches=[e for e in entities if e.dxftype()=='HATCH']
    require(len(hatches)==2*len(cuts),'SLOT_HATCH_COUNT')
    require(sum(e.dxf.layer.startswith('V') for e in entities)==len(cuts),'SLOT_PATH_COUNT')
    for index,item in enumerate(cuts):
        a,b=item['a'],item['b'];r=item['r'];pitch=item['pitch']
        y=216-101*index if len(cuts)==2 else 167
        origin=np.array([161,y])*s-.5*(a+b)
        tag='S'+str(index+1)
        words_need=[tag+'   /   Z   '+label(item['level'])]
        for j,pt in enumerate((a,b)):
            words_need.extend(['AB'[j]+'    X   '+label(pt[0]),'     Y   '+label(pt[1]),
                               '     '+' + '.join('F'+str(n) for n in item['faces'][j])])
            expected.append((pt+origin-[0,r],pt+origin+[0,r],True))
        ref.extend(words_need)
        expected.append((a+origin,b+origin,False))
        seq=[e for e in entities if e.dxf.layer=='V%02d-CUT'%(index+1)]
        require(len(seq)==1,'SLOT_MISSING_OUTLINE')
        path=sh.LineString(linepath(seq[0],1)-origin)
        error=path.hausdorff_distance(item['section'])
        require(path.is_ring and error<.001 and abs(path.length-item['section'].length)<.003,'SLOT_SHAPE')
        local=[]
        for h in hatches:
            require(len(h.paths)==1,'NESTED_FILL')
            poly=sh.Polygon(np.array(h.paths[0].vertices)[:,:2]-origin)
            require(poly.is_valid,'INVALID_HATCH')
            if item['material'].intersects(poly):local.append(poly)
        require(len(local)==2,'SLOT_FILL')
        fill=sh.union_all(local)
        require(abs(sum(q.area for q in local)-fill.area)<1.e-7 and
                fill.symmetric_difference(item['material']).area<.023,'SLOT_MATERIAL')
        results.append(dict(tag=tag,a_mm=a.tolist(),b_mm=b.tolist(),z_mm=item['level'],diameter_mm=2*r,
                       pitch_mm=pitch,faces=item['faces'],max_profile_error_mm=float(error),paper_y=y))
    require(all(words[k]==count for k,count in Counter(ref).items()),'SLOT_LABEL')
    observed=dims(doc,1,allow_diameter=True)
    require(len(observed)==len(expected),'SLOT_DIMS')
    for x,y,dia in expected:
        seen=[i for i,q in enumerate(observed) if q['diameter']==dia and q['axis']==int(dia) and
              np.linalg.norm(q['a']-x)<1.e-5 and np.linalg.norm(q['b']-y)<1.e-5]
        require(len(seen)==1,'SLOT_WITNESS')
        observed.pop(seen[0])
    return results

def _ink(pdf,cuts):
    out=subprocess.run(['pdftoppm','-singlefile','-gray','-r','254',str(pdf)],capture_output=True,check=True,timeout=90)
    ink=np.asarray(Image.open(io.BytesIO(out.stdout)))<187
    def fraction(x,y,w,h):
        return float(ink[round((297-y-h/2)*10):round((297-y+h/2)*10),
                         round((x-w/2)*10):round((x+w/2)*10)].mean())
    stats=[];s=.125 if len(cuts)==2 else .2
    for c in cuts:
        y=c['paper_y'];r=c['diameter_mm']/2/s;w=.5*c['pitch_mm']/s
        void=fraction(161,y+r*.52,w,r*.49)
        outside=[fraction(161,y+sign*(r+.55/s),w,.62/s) for sign in (1,-1)]
        require(void<.005,'SLOT_VOID_INK')
        require(min(outside)>.012,'SLOT_MISSING_MATERIAL_INK')
        stats.append(dict(void_ink=void,material_ink=outside))
    return stats

def verify(step,profile,folder,groups):
    marker=digest(step);cuts=_planes(step,groups)
    native=folder/'native';doc=ezdxf.readfile(native/'readback.dxf')
    records=_actual_page(doc,cuts,profile,marker)
    ink=_ink(native/'sheet.pdf',records)
    trust=read(folder/'checks.json')
    for f,k in [('sheet.dwg','dwg_hash'),('readback.dxf','readback_hash'),('sheet.pdf','pdf_hash')]:
        require(trust[k]==digest(native/f),'MODIFIED_'+f)
    require(marker==digest(step),'CHANGED_MODEL')
    proof=read(folder/'proof.json');result=check_page(native,proof,True)
    dimension_clearance(doc,read(native/'measured.json'))
    require(not analyze(folder)['flags'],'LEGIBILITY')
    return dict(status='REVIEW',approved=False,old_drawing='HOLD',scope='LOCAL_SLOT_SECTIONS_ONLY',
                model=marker,sections=records,ink=ink,dimensions=result['dimensions'],profile=profile)
