from verify153 import verify as precheck
from draft_sources import require
from detail154 import ledger,ledger_table,audit

def extended(r,plans,seal):
    mode=lambda m:[p for p in plans if p['mode']==m]
    f=25.4 if plans[0]['unit']=='in' else 1.
    if r['kind']=='part':
        from route154 import check_process
        return check_process(r,mode('APPROACH PLAN'),seal,f)
    if r['kind']=='assembly':
        from fit154 import verify as check
        return check(r,mode('INTERFACE REVIEW'),f)
    rows=ledger(r);pp=mode('NODE REVIEW')
    require(r['control']==rows==[v for p in pp for v in p['linked_items']],'NODE_CONTROL')
    require([t for p in pp for t in p['native']['rows'][2:]]==[ledger_table(t) for t in rows],'NODE_TABLE')
    detail=dict(control=len(rows))
    survey=[p for p in plans if p['mode'] in ('SERVICES','ANCHORS','WATER BARRIER')]
    if r.get('coordination'):
        require(r['coordination']['files'][0]['sha256']==plans[0]['source'],'SOURCE_LINK')
        detail.update(audit(r['coordination'],survey))
    else:require(not survey,'UNEXPECTED_SURVEY')
    return detail

def verify(r,plans,seal):
    a=precheck(r,plans,seal)
    a['decisions']=extended(r,plans,seal)
    return a
