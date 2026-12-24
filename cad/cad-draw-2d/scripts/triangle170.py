"""Three isolated observations and a local binding gate for mechanical plate briefs."""
from pathlib import Path
import json,hashlib
from native14 import read,digest
from verdict170 import decide,EDGES
from brief161parse import need
import intent170,projection170

FILES=('sheet.dwg','readback.dxf','measured.json','sheet.pdf')


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,
        separators=(',',':'),allow_nan=False).encode('utf8')).hexdigest()


def inspect(text,step,page,key,projection):
    """No shared expected geometry, no proof/spec and no previous result feed any pair."""
    step,page=Path(step),Path(page)
    raw=hashlib.sha256(text.encode('utf8')).hexdigest()
    def snapshot(name):
        if name=='source':return fingerprint([raw,key,projection])
        if name=='model':return digest(step)
        return fingerprint({n:digest(page/'native'/n) for n in FILES})
    checks=dict(source_model=lambda:intent170.model(text,step,key,projection),
                source_drawing=lambda:intent170.drawing(text,page,key,projection),
                model_drawing=lambda:projection170.audit(step,page,key,projection))
    rows=[];evidence={};changed=False
    for edge,ends in EDGES.items():
        seen={}
        state='UNKNOWN'
        try:
            for ep in ends:seen[ep]=snapshot(ep)
            record=checks[edge]()
            need(record.get('status')=='REVIEW' and record.get('approved') is False,'INVALID_REVIEW')
            if 'source' in ends:need(record['request_sha256']==raw,'TEXT_CHANGED')
            if 'model' in ends:need(record['step_sha256']==seen['model'],'STEP_CHANGED')
            if edge=='source_drawing':need(record['revision']=='1.7.0','REVISION')
            if edge=='model_drawing':need(record['plot_checked'],'NO_PRINT')
            need(seen=={ep:snapshot(ep) for ep in ends},'EVIDENCE_CHANGED')
            state='PASS'
        except Exception as err:
            record=dict(reason=str(err)[:250],error=type(err).__name__)
            if isinstance(err,(AssertionError,ValueError)) and len(seen)==2:state='FAIL'
        evidence[edge]=record
        rows.append(dict(edge=edge,status=state,observed=seen))
    verdict=decide(rows)
    for row in rows:
        try:changed|=any(snapshot(n)!=v for n,v in row['observed'].items())
        except OSError:changed=True
    if changed:verdict.update(status='HOLD',reason='EVIDENCE_CHANGED',suspect=[])
    return dict(**verdict,rows=rows,evidence=evidence,profile=key,projection=projection)


def recipe(req):
    """Front is at Z=T; serialize the editable dimensions, without claiming native history."""
    return dict(schema='mechanical-recipe/1.7.0',units='mm',display=req['unit'],
        origin='lower left on back face',front='+Z',cut_direction='-Z',stock_mm=req['stock_mm'],
        source=req['request_sha256'],operations=req['features'],native_history=False,
        conventions=dict(corner='x y lower left, a b width height',notch='x y lower left, a b width height',
            slot='x y center, a total length, b width',round='x y center, a diameter, b counterbore diameter',
            depth='blind or counterbore depth, otherwise through all'),approved=False)


def review(source,out,key,projection):
    """Recompute all edges before comparing the saved artifacts with their job binding."""
    from brief161parse import parse
    from brief161check import audit
    root=Path(out);source=Path(source)
    text=source.read_text('utf-8-sig').strip()
    result=inspect(text,root/'plate.step',root/'page',key,projection)
    if result['status']!='REVIEW':return result
    try:
        spec=parse(text,key,projection)
        need(text==(root/'request.txt').read_text('utf8').strip(),'ORIGINAL_CHANGED')
        need(spec==read(root/'spec.json') and recipe(spec)==read(root/'recipe.json'),'SPEC_CHANGED')
        need(result['evidence']['source_model']==read(root/'before.json'),'PRIOR_MODEL_CHANGED')
        paper=audit(spec,root)
        need(paper['status']=='REVIEW' and not paper['paper']['flags'],'PAPER')
        result.update(supplement=paper)
        for name in ['dwg_sha256','pdf_sha256','step_sha256','dxf_sha256']:
            need(result['evidence']['model_drawing'][name]==paper[name],'STALE_'+name)
            result[name]=paper[name]
        need(text==source.read_text('utf-8-sig').strip(),'SOURCE_CHANGED')
        if (root/'audit.json').exists():
            prior=read(root/'audit.json')
            need(prior['rows']==result['rows'] and prior['status']=='REVIEW','BINDING_CHANGED')
    except Exception as exc:
        result.update(status='HOLD',reason='SUPPLEMENT '+str(exc)[:240],suspect=[])
    return result
