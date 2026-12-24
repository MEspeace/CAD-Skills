"""Local paired cuts for a complete interior station without certified planar ends.
Never infer mouth, depth or machining direction from a single cross-section."""
import numpy as np
from incline163 import basis
from native14 import digest


def extra(step,first,book=None):
    import coverage163
    report=coverage163.inventory(step) if book is None else book
    if report['sha256']!=digest(step):raise ValueError('MIXED_RING_SOURCE')
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN,TopAbs_OUT
    from OCP.gp import gp_Pnt
    from derive14 import load
    _,solids=load(step);tools={}
    used={(q['body'],i) for q in first for i in q.get('walls',[])}
    result=[]
    for r in report['faces']:
        if r.get('material')!='INNER' or not r.get('sampled_ring'):continue
        walls=sorted(r['ring_faces']);bid=r['body']
        if any((bid,i) in used for i in walls):continue
        direction=np.array(r['axis']);point=r['axis_point_mm']+r['ring_station_mm']*direction
        f,s=basis(direction,-direction)
        if bid not in tools:tools[bid]=BRepClass3d_SolidClassifier(solids[bid-1])
        probe=tools[bid]
        # A station at a recess lip can appear circular yet touch a shoulder.
        # Require radial material tests at and on both sides of the station.
        rad=r['radius_mm']
        def certified(pt):
            gap=min(.002,rad*.002)
            for j in range(48):
                angle=(j+.33)*np.pi/24
                e=np.cos(angle)*f[0]+np.sin(angle)*f[1]
                for delta,wanted in ((gap,TopAbs_IN),(-gap,TopAbs_OUT)):
                    for shift in (-gap*2,0,gap*2):
                        probe.Perform(gp_Pnt(*(pt+e*(rad+delta)+shift*direction)),1.e-7)
                        if probe.State()!=wanted:return False
            return True
        if not certified(point):
            low,high=r['axial_range_mm']
            choices=(r['axis_point_mm']+(low+(high-low)*t)*direction for t in (.125,.875,.375,.625,.2,.8,.05,.95))
            point=next((q for q in choices if certified(q)),None)
            if point is None:continue
        result.append(dict(body=bid,face=min(walls),walls=walls,centre=point.tolist(),radius=r['radius_mm'],
                           direction=direction.tolist(),faceframe=f.tolist(),cutframe=s.tolist(),
                           witness=0.,kind='INTERNAL SLICE',view='RING',normal=(-direction).tolist(),
                           inclined=r['principal'] is None,id='B%d-R%d'%(bid,min(walls)),
                           score=250 if r['principal'] is None else 50))
        used.update((bid,i) for i in walls)
    return sorted(result,key=lambda q:-q['score'])
