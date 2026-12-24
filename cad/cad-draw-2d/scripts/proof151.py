"""Cross-sheet coverage checks. All comparisons on unrounded values unless checking printed cells."""
import csv,math,json
from pathlib import Path
from collections import Counter
import numpy as np
from native14 import read
from draft_sources import require
from witness151 import check_links
from construction151 import check_building
from machining151 import check_register

def quantitative(rows,expected,unit,precision):
    require(len(rows)==len(expected),'ROW_COUNT')
    for fields,values in zip(rows,expected):
        require(len(fields)==len(values),'COLUMN_COUNT')
        for field,value in zip(fields,values):
            if value is None:require(field=='-','MISSING_DATA_OVERRIDDEN')
            elif isinstance(value,str):require(field==value,'REFERENCE_DRIFT')
            else:require(abs(float(field.replace(',','.'))*unit-value)<=unit*.500001*10**(-precision)+1e-8,'CELL_NUMERIC_DRIFT')

def coverage(records,plans):
    kind=records['kind'];report=dict(scope=kind,certified=False)
    f=25.4 if plans[0]['unit']=='in' else 1.
    require(all(p['unit']==plans[0]['unit'] and p['source']==plans[0]['source'] for p in plans),'REVISION_OR_UNIT_MIX')
    selected=lambda mode:[p for p in plans if p['mode']==mode]
    def data(mode):return [x for page in selected(mode) for x in page['linked_items']]
    def rows(mode):return [x for page in selected(mode) for x in page['native']['rows'][2:]]
    if kind=='part':
        check_register(records)
        seg=records['holes'];stations=records['levels']
        require(data('AXIS REGISTER')==seg,'CYLINDER_RECORDS')
        require(data('FACE STATIONS')==stations,'PLANE_RECORDS')
        quantitative(rows('AXIS REGISTER'),[[s['id'],*s['uv_mm'],s['diameter_mm'],s['from_mm'],s['to_mm'],s['span_mm'],s['access']] for s in seg],f,5 if f>1 else 3)
        for p in selected('AXIS REGISTER'):
            points={x['key'] for x in p['notes'] if 'key' in x}
            require(points=={x['group'] for x in p['linked_items']},'UNLINKED_HOLE')
            for item in p['linked_items']:
                note=next(t for t in p['notes'] if t.get('key')==item['group'])
                ax='XYZ'.index(item['axis'])
                expect=np.delete(records['origins_mm'],ax)+np.array(item['uv_mm'])
                require(np.linalg.norm(expect-note['anchor_mm'])<1.e-5,'HOLE_LEADER')
        ordered=[]
        for p in selected('FACE STATIONS'):
            for index in range(3):
                for row in p['native']['rows'][2:]:
                    fields=row[index*4:index*4+4]
                    if fields[0]:ordered.append(fields)
        quantitative(ordered,[[t['key'],t['offset_mm'],t['step_mm'],str(len(t['faces']))] for t in stations],f,5)
        report.update(stations=len(stations),axes=len(records['axes']),segments=len(seg),faces=records['coverage'])
    elif kind=='assembly':
        check_links(records)
        links=records['occurrences']
        ids=[t['item'] for t in links]
        for mode in ['ASSEMBLY','BODY DETAILS','EXPLODED INDEX']:
            require([t['item'] for t in data(mode)]==ids,'MISSING_OCCURRENCE')
        require([t['code'] for t in links]==[t['code'] for t in data('EXPLODED INDEX')],'WRONG_REFERENCE')
        table=rows('EXPLODED INDEX')
        require(len(table)==len(records['quantities']),'PART_DEFINITION_COUNT')
        for code,title,qty,items in table:
            ref=[str(t['item']) for t in links if t['code']==code]
            require(ref and len(ref)==int(qty),'BOM_QUANTITY')
            require(items==','.join(ref) or (items=='SEE MAP' and len(','.join(ref))>13),'BOM_REFERENCE')
        report.update(occurrences=len(ids),references=len(table),pairs=len(records['pairs']),**records['contacts'])
    elif kind=='building':
        check_building(records)
        op=records['openings']
        require(data('OPENING KEY')==op,'OPENING_ROWS')
        quantitative(rows('OPENING KEY'),[[s['tag'],*s['offset_mm'],s['width_mm'],s['height_mm'],s['sill_mm'],str(s.get('host','-'))] for s in op],f,4 if f>1 else 2)
        for page in selected('OPENING KEY'):
            for item in page['linked_items']:
                marks=[t for t in page['notes'] if t.get('key')==item['tag']]
                require(len(marks)==1 and np.linalg.norm(np.subtract(marks[0]['anchor_mm'],item['centre_mm']))<.001,'OPENING_LEADER')
        sources=[t for p in plans[:1] for t in p['notes'] if 'id' in t]
        details=[t for p in selected('PLAN DETAILS') for t in p['notes'] if 'id' in t]
        require(len(details)==len(sources)>0,'DETAIL_COUNT')
        for q,t in zip(sources,details):
            require(all(q[z]==t[z] for z in ('id','object','source_mm','radius_mm')),'DETAIL_TARGET')
        wall=selected('WALL TRANSECTS')[0]
        for line in records['chains']:
            total=math.fsum(d['mm'] for d in wall['dimensions'] if d['axis']==line['axis'])
            require(abs(total-line['extent_mm'])<.0001,'DIMENSION_CHAIN')
        report.update(openings=len(op),unlinked=len(records['unlinked']),details=len(details),
                intervals=sum(len(t['intervals_mm']) for t in records['chains']))
    else:raise ValueError('UNKNOWN_REGISTER')
    return report

def mapping(folder,records):
    # Numeric identifiers only, not source-controlled commands, formulas or paths.
    fields={'part':['id','axis','group','uv_mm','diameter_mm','from_mm','to_mm','span_mm','access','faces'],
            'assembly':['item','code','product','subsolid','subsolid_count','path'],
            'building':['tag','source','host','opening','offset_mm','width_mm','height_mm','sill_mm','head_mm','meaning','status']}
    name=records['kind'];keys=fields[name]
    data=records[{'part':'holes','assembly':'occurrences','building':'openings'}[name]]
    with (Path(folder)/'mapping.csv').open('x',encoding='utf-8-sig',newline='') as fp:
        w=csv.writer(fp);w.writerow(keys)
        for row in data:
            values=[]
            for field in keys:
                value=row.get(field,'')
                if field=='path':value='/'.join(x['label'] for x in value)
                text=str(value) if value is not None else ''
                if text.lstrip().startswith(('=','+','-','@')) and not isinstance(value,(float,int)):text="'"+text
                values.append(text)
            w.writerow(values)
