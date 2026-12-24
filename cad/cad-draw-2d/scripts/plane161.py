"""Supplement a verified single part with a specified planar face in true size.
A face boundary study does not assert visibility of the surrounding solid."""
import argparse
from pathlib import Path
import numpy as np
import ezdxf
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopAbs import TopAbs_FACE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from face160 import _outline,_frame
from face160check import _plot
from oracle156 import _solid,_shapes
from draft_sheet import Page,ratio
from draft154 import save
from draft_sources import require
from native14 import read,digest
from layout158 import choose
from detail158 import export
from reading157 import validated_master
from audit156 import on

ANCHOR=(166.,157.)


def normal(face):
    ad=BRepAdaptor_Surface(face)
    require(ad.GetType().name=='GeomAbs_Plane','NEED_PLANAR_FACE')
    n=np.array(ad.Plane().Axis().Direction().Coord())
    return -n if face.Orientation()==TopAbs_REVERSED else n


def category(n):
    return 'PARTIAL FACE' if max(abs(n))>1-1.e-10 else 'AUXILIARY FACE'


def labels(j,n,frame):
    def spec(name,a):return name+'   '+'  '.join('%.5f'%(0 if abs(t)<.000005 else t) for t in a)
    return [category(n),'F'+str(j).zfill(4),spec('N',n),spec('U',frame[0]),spec('V',frame[1])]


def make(step,src,j):
    m,_=validated_master(src);st=read(src/'status.json')
    require(st['solids']==1 and m['source']==digest(step)==st['source_sha256'],'SOURCE')
    faces=list(_shapes(_solid(str(step)),TopAbs_FACE))
    require(type(j)==int and 1<=j<=len(faces),'FACE_ID')
    face=TopoDS.Face(faces[j-1]);n=normal(face);frame=_frame(n)
    paths=_outline(face,frame)
    require(paths,'NO_TRIM')
    span=np.ptp(np.vstack(paths),0)
    s=choose(max(span[0]/216,span[1]/149),m['profile'])
    require(min(span)/s>=15,'USE_SEGMENTED_REVIEW')
    p=Page(m['profile'],st['title'],s,dict(sha256=m['source']),'TRUE SHAPE',1)
    p.job['purpose']='Mechanical A3 review'
    for e in p.entities:
        if e.get('value')=='REV   1.5.4':e['value']='REV   1.6.1'
    p.notes=['REV   1.6.1' if t=='REV   1.5.4' else t for t in p.notes]
    p.line(286,36,286,269,'outline');p.line(286,223,415,223)
    kind,id_,*vectors=labels(j,n,frame)
    p.text(296,247,kind,4.2);p.text(296,232,id_,3.6)
    p.text(296,204,'LOCAL FRAME   /   XYZ',3.5)
    for i,name in enumerate(vectors):p.text(296,190-12*i,name,3.)
    p.text(296,141,'LOOK ALONG  -N',3.2)
    p.text(296,129,'RIGHT  +U     UP  +V',3.2)
    p.line(286,110,415,110)
    p.text(296,96,'FACE BOUNDARY ONLY')
    p.text(296,82,'SIZES ARE FACE EXTENTS')
    p.text(296,68,'KEEP PARENT VIEWS')
    v=p.locate(dict(name=id_,paths=paths,proof={}),ANCHOR)
    for k in range(2):p.dimension(v,k,-11)
    r=dict(sha256=m['source'],frame=frame.tolist(),projection_span_mm=span.tolist(),
           projected_face=j,kind=kind,profile=m['profile'],approved=False)
    return p,r


def verify(step,src,j,folder):
    f=read(folder/'face.json');key=read(src/'status.json')['profile']
    require(f['projected_face']==j and f['profile']==key and digest(step)==f['sha256']==read(src/'status.json')['source_sha256'],'IDENTITY')
    face=TopoDS.Face(list(_shapes(_solid(str(step)),TopAbs_FACE))[j-1])
    ad=BRepAdaptor_Surface(face);require(ad.GetType().name=='GeomAbs_Plane','NONPLANAR')
    n=np.array(ad.Plane().Position().Direction().Coord())
    if face.Orientation()==TopAbs_REVERSED:n=-n
    rows={j:dict(samples=[dict(normal=n)])}
    root=folder/'1/native';d=ezdxf.readfile(root/'readback.dxf');unit=25.4 if key=='US-M' else 1.
    sc=d.header['$LTSCALE']*unit
    require(d.units==(1 if key=='US-M' else 4) and sc>0,'UNITS')
    words={t.dxf.text for t in d.modelspace().query('TEXT') if on(d,t)}
    require(set(labels(j,n,f['frame']))<=words and 'REV   1.6.1' in words and
            any(a.endswith(' /     '+ratio(round(sc,9))) for a in words),'FACE_LABEL')
    return _plot(step,d,unit,sc,f,rows,read(root/'measured.json'),anchor=ANCHOR)


def run(step,src,j,dest,dll):
    p,record=make(step,src,j)
    dest.mkdir(parents=True,exist_ok=False);save(dest/'face.json',record)
    export(p,dest/'1',dll)
    result=verify(step,src,j,dest)
    result.update(status='REVIEW',kind=record['kind'],approved=False)
    save(dest/'audit.json',result)
    return result


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for k in ('step','master','out'):a.add_argument(k,type=Path)
    a.add_argument('--face',type=int,required=True);a.add_argument('--dll',type=Path,required=True)
    args=a.parse_args()
    print(run(args.step,args.master,args.face,args.out,args.dll))
