"""Paper-space mechanical decisions for a verified three-view set. Local drafting policy, not a code."""
import numpy as np
import shapely as sh
from draft_sources import require
from layout158 import choose
from model157 import frame_of
from multi159 import exterior,separate
from focus158 import search
import chain161


def choose_view(*,visible=True,oblique=False,missing_direction=False,interior='none',
                supported=False,readable=True,explicit_note=False):
    """Function before density. A leader can resolve size, never an unseen contour."""
    require(interior in ('none','local','distributed'),'INTERIOR_CLASS')
    if oblique:return 'AUXILIARY_REQUIRED'
    if missing_direction:return 'PARTIAL_REQUIRED'
    if interior=='distributed':return 'OFFSET_SECTION'
    if interior=='local' or not visible:
        if not supported:return 'SECTION_REQUIRED'
        return 'LOCAL_CUT' if readable else 'LOCAL_CUT_ENLARGED'
    return 'ORDINARY' if readable or explicit_note else 'ENLARGED'


def paper(m,section,levels=3):
    first=m['notes'][0]['projection']=='first'
    w,h=np.ptp(m['views'][0]['exact_box'],0);d=np.ptp(m['views'][1]['exact_box'],0)[1]
    # Reserve true aligned front / top and shared front / side heights. A-A can
    # occupy the diagonally opposite quadrant without shrinking one projection.
    a=max(w+d,2*w if section else 0)
    need=max(a/277,(h+d)/(166-10*max(0,levels-1)))
    s=choose(need,m['profile'])
    W,H,D=w/s,h/s,d/s
    dx=(365-W-max(D,W if section else 0))/3
    xl=37+dx;xr=402-dx
    xf= (xr-W/2 if first else xl+W/2)
    xs=xl+D/2 if first else xr-D/2
    xa=xl+W/2 if first else xr-W/2
    gap=(234-H-D-10*(levels-1))/3
    yf=283-gap-H/2-10*(levels-1) if first else 48+gap+H/2+10*(levels-1)
    yt=48+gap+D/2 if first else 283-gap-D/2
    return dict(scale=s,anchors=[[xf,yf],[xf,yt],[xs,yf],[xa,yt]][:3+int(section)],
                ordinary_mm=[[W,H],[W,D],[D,H]],projection='first' if first else 'third')


def demand(m,s):
    """Estimate from ink lengths, never entity/vertex counts, hatch or axes."""
    top=m['views'][1]
    lo,hi=np.array(top['exact_box'])
    W,H=hi-lo
    hidden=sh.MultiLineString(top['hidden']) if top['hidden'] else sh.LineString()
    # Ignore isolated short dashes. Require useful lengths across separated bands.
    shares=[]
    for a,b in zip(np.linspace(*[lo[0],hi[0]],5)[:-1],np.linspace(lo[0],hi[0],5)[1:]):
        shares.append(hidden.intersection(sh.box(a,lo[1],b,hi[1])).length)
    occupied=[i for i,r in enumerate(shares) if r>max(.29*H,2*s)]
    load=hidden.length/(W+H)
    state='none'
    if load>.45 and occupied:state='local'
    if load>1.24 and len(occupied)>=3:state='distributed'
    return dict(interior=state,hidden_load=round(load,4),bands=occupied,
                hidden_paper_mm=[round(t/s,2) for t in shares])


def select(m,step,options=None):
    if options is None:options={}
    require(isinstance(options,dict) and set(options)<={'x','y','oblique','missing_direction','section','detail_pitch_mm'},'UNKNOWN_REQUEST')
    for k in ('x','y'):
        require(k not in options or isinstance(options[k],dict),'STATION_REQUEST')
    for k in ('oblique','missing_direction','section'):
        require(type(options.get(k,False))==bool,'BOOLEAN_REQUEST')
    for k in ('oblique','missing_direction'):
        require(not options.get(k),choose_view(**{k:True}))
    pitch=options.get('detail_pitch_mm',1.15)
    require(type(pitch) in (int,float) and .25<=pitch<=5,'PITCH_TARGET')
    plain=paper(m,False);full=paper(m,True)
    visibility=demand(m,plain['scale'])
    local=None
    if visibility['interior']=='local' and not options.get('section'):
        try:local=search(m,step)
        except ValueError as exc:
            if str(exc)!='NO_SUPPORTED_DETAIL':raise
        if local and local['mode']!='LOCAL CUT':local=None
    section=bool(options.get('section') or visibility['interior']=='distributed'
                 or (visibility['interior']=='local' and local is None))
    sheet=full if section else plain
    s=sheet['scale']
    reason='EXPLICIT' if options.get('section') else 'DISTRIBUTED' if visibility['interior']=='distributed' else 'NO_SAFE_BREAK' if section else 'LOCAL' if local else 'EXTERNAL'
    # Inspect a fixed grid of real local ink, then combine only independent demands.
    # A long smooth curve does not count as a cluster of machining features.
    candidates=[];peak=[]
    for j in ([1] if local else [0,1,2]):
        model=dict(m,views=list(m['views']));model['views'][1]=m['views'][j]
        pool,_=exterior(model)
        for z in pool:
            width=min(z['width'],z['height'])/s
            # Estimated graphic pitch inside the window, distinct from a tolerance.
            spacing=np.sqrt(z['width']*z['height'])/(s*z['density'])
            if z['density']>=5.0 and spacing<pitch and width>.3:
                candidates.append((spacing,j,dict(z,pitch_mm=spacing)))
        if pool:peak.append([j,round(pool[0]['density'],2)])
    key=m['profile']
    chosen=[];parent=1
    if local:chosen=[local]
    candidates.sort(key=lambda q:(q[0],q[1],q[2]['window']))
    # Do not add a second view just because space is available. A second
    # cluster must independently exceed a stricter threshold outside the first.
    for spacing,j,z in candidates:
        if chosen and (j!=parent or spacing>.64*pitch or not all(separate(z,a) for a in chosen)):continue
        if chosen and not local and spacing>1.8*chosen[0]['pitch_mm']:continue
        parent=j;chosen.append(z)
        if len(chosen)==2:break
    slots=[(25,48,390,221)] if len(chosen)==1 else [(25,48,195,221),(220,48,195,221)]
    zones=[dict(d,slot=slot,letter=chr(66+i)) for i,(d,slot) in enumerate(zip(chosen,slots))]
    detail_scale=choose(max(max(z['width']/(z['slot'][2]-44),z['height']/171) for z in zones),key) if zones else None
    if zones:require(detail_scale<s,'NO_USEFUL_GAIN')
    return dict(source=m['source'],sheet=sheet,section=section,reason=reason,
        alternatives=[plain['scale'],full['scale']],visibility=visibility,peak_density=peak,
        pitch_target_mm=pitch,candidate_windows=len(candidates),parent=parent,zones=zones,scale=detail_scale,
        locator_scale=s,requested=options,unresolved_small_views=[i for i,v in enumerate(sheet['ordinary_mm']) if min(v)<12])


def holes(m,reg):
    """Only complete face-on axial groups already verified against STEP."""
    u,v,n=frame_of(m['notes'][0]['axes'])
    result=[]
    for t in reg.get('features',[]):
        if t.get('kind')!='chain' or t.get('role')!='I' or t.get('state')!='CLEAR':continue
        ax='XYZ'.index(t['axis'])
        if abs(n[ax])<.99:continue
        r=np.array(reg['origin_mm'],float)
        r[np.arange(3)!=ax]+=t['uv']
        result.append((np.array([r@u,r@v]),t['id']))
    return result


def stations(m,reg,k,side,explicit=None):
    front=m['views'][0];box=np.array(front['exact_box'])
    pts=np.vstack(front['paths']);nodes=[];deferred=[]
    for val in box[:,k]:
        ends=pts[np.abs(pts[:,k]-val)<.001]
        require(len(ends)>0,'EXTREME_UNSUPPORTED')
        pt=ends[np.argmax(ends[:,1-k]*side)].copy();pt[k]=val
        nodes.append((pt,'EXTENT'))
    pool=holes(m,reg)
    for point,label in sorted(pool,key=lambda x:(-x[0][1-k]*side,x[1])):
        if any(abs(a[k]-point[k])<1.e-7 for a,_ in nodes):continue
        require(box[0,k]<point[k]<box[1,k],'CENTRE_OUTSIDE')
        nodes.append((point,label))
    nodes.sort(key=lambda t:t[0][k])
    if explicit is not None:
        require(isinstance(explicit,dict) and set(explicit)=={'at_mm','policy'},'STATION_REQUEST')
        loc=explicit['at_mm'];policy=explicit['policy']
        require(isinstance(loc,list) and len(loc)>=2 and all(type(x) in (int,float) and np.isfinite(x) for x in loc),'STATION_VALUE')
        require(isinstance(policy,dict) and not policy.get('tolerances') and not policy.get('limits') and not policy.get('references'),'USE_CHAIN_REGISTER_FOR_LIMITS')
        matches=[]
        for t in loc:
            sel=[q for q in nodes if abs(q[0][k]-box[0,k]-t)<.00001]
            require(len(sel)==1,'STATION_NOT_UNIQUE')
            matches.append(sel[0])
        require(matches[0][1]==matches[-1][1]=='EXTENT','EXTENTS_REQUIRED')
        deferred=[b for a,b in nodes if b not in {q[1] for q in matches}]
        nodes=matches
    else:policy=None
    return nodes,deferred,policy


def pack(m,reg,k,s,explicit=None):
    side=(1 if m['notes'][0]['projection']=='first' else -1)
    nodes,pending,policy=stations(m,reg,k,side,explicit)
    # Automatic subsets are graphic proposals only. Never thin mandatory data.
    if explicit is None:
        ends=[nodes[0],nodes[-1]]
        for a,b in sorted(nodes[1:-1],key=lambda q:-min(abs(q[0][k]-t[0][k]) for t in (nodes[0],nodes[-1]))):
            if len(ends)>=4 or min(abs(a[k]-p[k]) for p,_ in ends)<s*6:pending.append(b)
            else:ends.append((a,b))
        nodes=sorted(ends,key=lambda q:q[0][k])
    loc=[float(x[k]-nodes[0][0][k]) for x,b in nodes]
    draft=chain161.propose(loc,policy)
    require(draft['status']=='REVIEW','CHAIN_'+draft['reason'])
    lanes=[]
    for e in sorted(draft['edges'],key=lambda r:r['mm']):
        i,j=e['i'],e['j']
        if explicit is not None:require(e['mm']/s>=6,'MANDATORY_SPAN_NEEDS_DETAIL')
        for h,L in enumerate(lanes+[[]]):
            if all((loc[i]-loc[b])/s>6 or (loc[a]-loc[j])/s>6 or
                   (i==b or j==a) and min(e['mm'],loc[b]-loc[a])/s>18 for a,b in L):
                if not L:lanes.append(L)
                L.append((i,j));e['lane']=h;break
    require(len(lanes)<=3,'MANDATORY_LANES_OVERFLOW')
    return dict(axis=k,side=side,stations_mm=loc,witnesses=[x.tolist() for x,b in nodes],
                ids=[b for x,b in nodes],deferred_stations=sorted(pending),proposal=draft)
