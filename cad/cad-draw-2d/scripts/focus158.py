"""Select a dense region on a verified top view and cut ONLY within one leg.
All geometry stays in the model's U,-N coordinates, millimetres, until placement."""
import math
import numpy as np
import shapely as sh
from draft_sources import require
from repair_views import lines
from model157 import frame_of
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Lin,gp_Dir,gp_Pnt
from derive14 import load


def regions(section):
    return [(sh.Polygon(p['outer'],p['holes']),p) for p in section['rings']]


def wave(x,y,rx,ry):
    a=np.arange(128)*math.pi/64
    r=1+.041*np.cos(9*a)+.029*np.sin(13*a)
    return sh.Polygon(np.array([x+r*rx*np.cos(a),y+r*ry*np.sin(a)]).T)


def support(step,axes):
    """A break boundary may not cross empty space or float over a rear body."""
    body,_=load(step)
    tool=IntCurvesFace_ShapeIntersector()
    tool.Load(body,1.e-7)
    u,v,n=frame_of(axes)
    direction=gp_Dir(*v)
    def check(g,level):
        for x,y in list(g.exterior.coords)[:-1]:
            tool.Perform(gp_Lin(gp_Pnt(*(u*x-n*y+level*v)),direction),1.e-5,1.e6)
            if not tool.IsDone() or not tool.NbPnt():return False
        return True
    return check


def search(master,step):
    top,cut=master['views'][1],master['views'][3]
    route=master['notes'][0]
    box=np.array(top['exact_box']);w,h=box[1]-box[0]
    area=sh.union_all([a for a,r in regions(cut)])
    require(not area.is_empty,'EMPTY_CUT')
    def traces(paths):return sh.MultiLineString(paths) if paths else sh.LineString()
    visible=traces(top['paths'])
    hidden=traces(top['hidden'])
    section=traces(cut['paths'])
    # Local pitch is measured by actual length inside a window; a tessellated
    # curve does not win merely because it contains many vertices.
    candidates=[]
    for i,(a,b,depth) in enumerate(route['bands']):
        left=max(a,box[0,0]);right=min(b,box[1,0])
        for frac in [.31,.45]:
            width=min(.965*(right-left),w*frac,h*.89)
            height=min(.8*h,width*1.08)
            if min(width,height)<.02:continue
            for x in np.linspace(left+.51*width,right-.51*width,5):
                for y in np.linspace(box[0,1]+.51*height,box[1,1]-.51*height,11):
                    size=np.array([width,height])
                    window=sh.box(x-width/2,y-height/2,x+width/2,y+height/2)
                    material=area.intersection(window)
                    if material.area<.006*window.area:continue
                    outside=visible.intersection(window).length
                    behind=hidden.intersection(window).length
                    inside=section.intersection(window).length
                    if outside<.04*width or inside<.05*width:continue
                    density=(outside+.38*behind+inside)/math.sqrt(window.area)
                    score=density*(.65+min(.35,material.area/window.area))
                    candidates.append((score,dict(leg=i+1,level=depth,window=list(window.bounds),
                        width=width,height=height,model_center=[x,y],density=density,mode='SECTION LEG')))
    require(candidates,'NO_SUPPORTED_DETAIL')
    candidates.sort(key=lambda a:-a[0])
    supported=support(step,route['axes'])
    best=candidates[0][0];chosen=candidates[0][1]
    # Prefer a true local opening when the break is supported on the near side
    # AND exposes section geometry, not just a patch of arbitrary hatching.
    for score,d in candidates[:68]:
        if score<best*.48:break
        x,y=d['model_center'];w0=d['width'];h0=d['height']
        for dx,dy,r in [(0,0,.395),(0,0,.31),(-.12,0,.295),(.12,0,.295),(0,-.12,.30),(0,.12,.30)]:
            g=wave(x+w0*dx,y+h0*dy,w0*r,h0*r)
            ratio=area.intersection(g).area/g.area
            if not .045<ratio<.955 or section.intersection(g).length<.24*w0:continue
            if not supported(g,d['level']):continue
            chosen=dict(d,mode='LOCAL CUT',wave=list(g.exterior.coords))
            break
        if 'wave' in chosen:break
    chosen.update(candidates=len(candidates),peak_score=best)
    return chosen


def clip(v,mask,keep_hidden=False):
    data=dict(paths=[],hidden=[],rings=[],tags=[],name=v['name'],proof={})
    for i,p in enumerate(v['paths']):
        chain=sh.LineString(p)
        snippets=[chain] if mask.covers(chain) else lines(chain.intersection(mask))
        for part in snippets:
            if part.length<1.e-7:continue
            data['paths'].append(np.array(part.coords))
            data['tags'].append(v['tags'][i] if v['tags'] else 'FACE')
    if keep_hidden:
        for p in v['hidden']:
            chain=sh.LineString(p)
            data['hidden'].extend(np.array(t.coords) for t in
                ([chain] if mask.covers(chain) else lines(chain.intersection(mask))) if t.length>1.e-7)
    for region,r in regions(v):
        for p in sh.get_parts(region.intersection(mask)):
            if p.geom_type=='Polygon' and p.area>1.e-10:
                data['rings'].append(dict(outer=np.array(p.exterior.coords),
                    holes=[np.array(z.coords) for z in p.interiors],item=r['item'],hatch=r['hatch']))
    return data


def views(master,d):
    top,cut=master['views'][1],master['views'][3]
    window=sh.box(*d['window'])
    before=clip(top,window,True)
    mask=sh.Polygon(d['wave']) if 'wave' in d else window
    after=clip(cut,mask)
    if 'wave' in d:
        require(window.contains(mask),'BREAK_AT_CROP')
        outside=clip(top,window.difference(mask),True)
        for k in ('paths','hidden','tags'):after[k].extend(outside[k])
    require(before['paths'] and after['paths'] and after['rings'],'NO_DETAIL')
    return before,after
