"""One explicitly scoped local engineering job. No recursive directory inference or source writes."""
from .ledger import Ledger,read,write,require,file_hash
from pathlib import Path

def review(out,*,step=None,dxf=None,pdf=None,dwg=None,measure=None,contract=None,et=None,prior=None,native=None,
           reference=None,blind=False,skip_projection=False,proof=None):
    files=dict(step=step,dxf=dxf,pdf=pdf,dwg=dwg,measure=measure,contract=contract,et=et,prior=prior,native=native,reference=reference,proof=proof)
    scope='INFER' if blind else 'SHEET' if skip_projection else 'MODEL_SHEET' if step and dxf else 'MODEL' if step or et else 'DRAWING'
    j=Ledger(files,out,scope)
    try:
        cfg=read(contract) if contract else {}
        if proof:
            expected=read(proof)['hashes']
            require(expected=={k:j.files[v] for k,v in [('sheet.dwg','dwg'),('sheet.pdf','pdf'),('measured.json','measure'),('readback.dxf','dxf')]},'STALE_CAPTURE')
        if cfg.get('source') and step:require(cfg['source']==j.files['step'],'STALE_STEP')
        if blind:cfg={}
        if et:
            from .models import native_et
            native_et(j,et,prior,native)
        if pdf:
            from .printcheck import render
            words=render(j,pdf,cfg)
        else:words=None
        if dxf:
            from .drawing import inspect
            inspect(j,dxf,measure,cfg,words,reference)
            if not step:j.issue('NO_MODEL_REFERENCE')
            if not pdf:j.issue('NO_PRINT')
        if dwg and not (dxf and measure):j.issue('NATIVE_CAPTURE_REQUIRED')
        if pdf and not dxf:j.issue('NO_DXF_INVENTORY')
        if skip_projection:j.issue('SHEET_ONLY_NO_3D')
        elif step:
            from .models import geometry
            geometry(j,Path(step),Path(dxf) if dxf else None,cfg.get('views'))
            if cfg.get('views') and dxf and cfg.get('scope')=='GEOMETRY_REVIEW':
                from .delta import path_check
                path_check(j,step,dxf,cfg['views'])
                if pdf and any(v.get('hidden_sequence')=='CONTINUOUS_DASH' for v in cfg['views']):
                    from .dash182 import audit
                    audit(j,pdf,dxf,cfg)
            if not dxf:j.issue('MODEL_ONLY')
        if not (step or dxf or pdf or et):j.issue('NO_SUPPORTED_EVIDENCE')
        if not cfg.get('views') and step and dxf:j.issue('UNREGISTERED_VIEWS')
        if not contract and not prior:j.issue('NO_ORIGINAL_BRIEF')
        if contract and not blind and 'texts' in cfg:
            j.meta['texts']=cfg['texts']
        return j.seal()
    except Exception as e:
        write(j.out/'failure.json',dict(status='HOLD',approved=False,error=type(e).__name__,reason=str(e)[:350]))
        raise

def capture(folder,out,**options):
    folder=Path(folder)
    return review(out,**{k:folder/f for k,f in [('dxf','readback.dxf'),('pdf','sheet.pdf'),('dwg','sheet.dwg'),('measure','measured.json')]},**options)
def case(src,out,*,blind=False,skip_projection=False):
    src=Path(src)
    return capture(src/'native',out,step=src/'model.step',contract=None if blind else src/'contract.json',
                   proof=src/'ready.json',blind=blind,skip_projection=skip_projection)
