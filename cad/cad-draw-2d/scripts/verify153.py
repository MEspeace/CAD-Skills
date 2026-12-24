"""Bind additional measurements and tables to the correct model and page."""
from verify152 import verify as previous
from proof151 import quantitative
from draft_sources import require

def extended(r,plans):
    f=25.4 if plans[0]['unit']=='in' else 1.
    def select(mode):return [p for p in plans if p['mode']==mode]
    def linked(mode):return [x for p in select(mode) for x in p['linked_items']]
    def rows(mode):return [x for p in select(mode) for x in p['native']['rows'][2:]]
    if r['kind']=='part':
        from probe153 import validate
        counts=validate(r)
        t='BORE VERIFICATION'
        require(r['gauges']==linked(t),'GAUGE_REGISTER')
        quantitative(rows(t),[[q['key'],q['axis'],q['minimum_mm'],q['sweep']['d_mm'],str(len(q['diameters'])),
            q['passage'],str(len(q['gaps'])),' '.join(q['tags'][:3])] for q in r['gauges']],f,6)
        return dict(gauges=counts,diameters=sum(len(q['diameters']) for q in r['gauges']))
    if r['kind']=='assembly':
        from clash153 import validate
        return validate(r,select('INTERFERENCE'),f)
    from node153 import validate
    report=validate(r,select('JUNCTION DETAIL'),f)
    from layer153 import validate as layers
    count=layers(r,select('LAYER SECTION'))
    if count:report['layer_sections']=count
    return report

def verify(r,plans,seal):
    report=previous(r,plans,seal)
    report['review']=extended(r,plans)
    return report
