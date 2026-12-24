"""Host-side public test fixtures. Read native files in isolated AutoCAD copies."""
import sys,hashlib,json,pathlib,urllib.request as web,urllib.parse,os,traceback
from native14 import backend,write,read,digest
h=pathlib.Path(sys.argv[1]);d=h/'foreign';d.mkdir(exist_ok=True)
sources=[(h/'authority.json',[0,2,4,10]),(pathlib.Path('CAD144/source/ezdxf.json'),[109]),(pathlib.Path('CAD144/source/FreeCAD-library.json'),[2912])]
for index,(src,ids) in enumerate(sources):
 meta=read(src)
 for i in ids:
    row=meta['files'][i];label=f'R{index}{i}';base=d/label;base.mkdir(exist_ok=True)
    try:
        if (base/'ready.json').exists():continue
        link=f"https://raw.githubusercontent.com/{meta['repo']}/{meta['sha']}/"+urllib.parse.quote(row['path'])
        f=base/'source.dwg'
        if not f.exists():
            data=web.urlopen(link,timeout=25).read()
            if len(data)!=row['size'] or not data.startswith(b'AC10'):raise ValueError('not DWG')
            if row.get('sha') and len(row['sha'])==40:
                assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\x00'+data).hexdigest()==row['sha']
            f.write_bytes(data)
        native=base/'first'
        if not (native/'measured.json').exists():backend(f,native,dict(scale=1,census180=True),h.parent/'1.8.0/bin-final/CadReview14.dll',plot=False,recheck=True)
        import ezdxf,collections
        doc=ezdxf.readfile(native/'readback.dxf')
        data=dict(repo=meta['repo'],path=row['path'],url=link,sha=digest(f),size=f.stat().st_size,units=doc.units,
          lo=list(doc.header['$EXTMIN']),hi=list(doc.header['$EXTMAX']),types=collections.Counter(e.dxftype() for e in doc.modelspace()))
        print(label,data['units'],data['lo'],data['hi'],data['types'],flush=True);write(base/'ready.json',data)
    except Exception:traceback.print_exc()
