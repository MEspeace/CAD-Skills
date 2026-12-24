"""Apply two reversible mutations in memory to each actual detail readback."""
import ezdxf,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from draft_check import check_geometry
from native14 import read

def controls(root):
    row=read(root/'proof.json')
    model=ezdxf.readfile(root/'native/readback.dxf')
    check_geometry(row,model)
    m=model.modelspace()
    candidates=[e for e in m if e.dxf.layer.startswith('V') and e.dxftype() in ('LINE','LWPOLYLINE')]
    edge=next((e for e in candidates if e.dxf.layer.endswith('-HID')),candidates[0])
    results={}
    for mode in ('missing','duplicate'):
        if mode=='missing':m.unlink_entity(edge)
        else:
            extra=edge.copy()
            m.add_entity(extra)
        try:
            check_geometry(row,model)
        except (AssertionError,RuntimeError,ValueError) as exc:
            results[mode]=str(exc)[:100]
        else:
            raise AssertionError('Not detected '+str(root))
        if mode=='missing':m.add_entity(edge)
        else:m.delete_entity(extra)
    check_geometry(row,model)
    return dict(profile=row['profile'],case=root.parent.name,page=root.name,layer=edge.dxf.layer,errors=results)

if __name__=='__main__':
    work=Path(sys.argv[1])
    items=[]
    for orig in sorted((work/'issue1').glob('*/layout.json')):
        case=orig.parent.name
        p=work/'issue2'/case
        if not p.exists():p=orig.parent
        items.extend(controls(v.parent) for v in sorted(p.glob('*/proof.json')))
    print(len(items),len({r['profile'] for r in items}),items[:1])
    Path(sys.argv[2]).write_text(json.dumps(items,indent=1),'utf8')
