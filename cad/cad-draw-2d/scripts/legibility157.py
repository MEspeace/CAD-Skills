"""Paper-mm preflight for the project A3 sheets. These thresholds are local review targets."""
import json
from pathlib import Path
import ezdxf,numpy as np,shapely as sh
from native14 import read
from draft_check import collision_report
from audit156 import on,poly

def analyze(page):
    n=Path(page)/'native';p=read(page/'proof.json');measures=read(n/'measured.json')
    doc=ezdxf.readfile(n/'readback.dxf');m=doc.modelspace()
    scale=float(doc.header['$LTSCALE'])
    boxes=collision_report(measures,p);heights=[];tables=[];labels=[];strokes=[]
    for e in m:
        if not on(doc,e):continue
        name=e.dxftype()
        if name=='ACAD_TABLE':
            for t in e.virtual_entities():
                if t.dxftype()!='MTEXT' or not t.plain_text().strip():continue
                tables.append(float(t.dxf.char_height)/scale)
        if name=='TEXT':labels.append(e.dxf.height/scale)
        if name=='DIMENSION':
            heights.extend(t.dxf.char_height/scale for t in e.get_geometry_block() if t.dxftype()=='MTEXT')
        if name in ('LINE','LWPOLYLINE') and not (name=='LWPOLYLINE' and e.closed):
            strokes.append((e.dxf.layer,sh.LineString(poly(e)/scale)))
    # Include reference axes, borders and hidden strokes, beyond view/text checks.
    tree=sh.STRtree([s for layer,s in strokes])
    intrusions=[]
    for record in measures:
        if record['kind']=='TABLE':continue
        for geom in record.get('boxes',[record['box']]):
            bb=sh.box(*(np.array(geom)/scale))
            if bb.area<1.e-7:continue
            items=tree.query(bb.buffer(.15),predicate='intersects')
            if len(items):
                intrusions.append({'text':record.get('text',str(record.get('values'))),'layers':sorted({strokes[j][0] for j in items})})
    note=[]
    if boxes['intersections'] or intrusions:note.append('TEXT_OR_STROKE')
    def stats(v):
        return dict(count=len(v),min_mm=round(float(min(v)),4) if v else None,small=sum(x<2.4999 for x in v))
    if any(x<2.4999 for x in tables+heights+labels):note.append('SMALL_TEXT')
    sizes=[(np.ptp(np.array(v['bounds']),axis=0)/p['scale']).round(3).tolist() for v in p['views']]
    tiny=[i+1 for i,(w,h) in enumerate(sizes) if (min(w,h)<15. or max(w,h)<45.) and p['mode'] in ('OFFSET SECTION','VIEW DETAIL')]
    if tiny:note.append('ENLARGE')
    return dict(mode=p['mode'],labels=stats(labels),table=stats(tables),dimensions=stats(heights),width_height_mm=sizes,tiny_views=tiny,
                text_collisions=boxes['intersections'],near_lines=intrusions,flags=note,approved=False)
def summary(rows):
    return dict(pages=len(rows),height_alerts=sum('SMALL_TEXT' in x['flags'] for x in rows),
        small_views=sum(len(x['tiny_views']) for x in rows),line_alerts=sum(bool(x['near_lines']) for x in rows),
        overlaps=sum(len(x['text_collisions']) for x in rows),dimension_texts=sum(x['dimensions']['count'] for x in rows),
        table_cells=sum(x['table']['count'] for x in rows),min_text_mm=min(x[cat]['min_mm'] for x in rows for cat in ['labels','dimensions','table'] if x[cat]['count']))
if __name__=='__main__':
    import sys
    for d in sys.argv[1:]:
        a=analyze(Path(d));print(json.dumps(a,indent=1))
