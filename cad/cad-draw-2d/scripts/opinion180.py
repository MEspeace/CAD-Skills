"""Check the live provider receipt against current ET. Reads a host-owned log, never a drawing-supplied file."""
from pathlib import Path
import json,base64
from engine180 import matrix,SCOPES
from gate180 import coverage,FIELDS
from checkpoint180 import current,status
from startup171 import unique
from prepare180 import must,findings

def loads(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda t:(_ for _ in ()).throw(ValueError('BAD_NUMBER')))

def reconcile(path,revision,reply,seen):
    expected={i[1]:i[2] for i in matrix(path,revision)['rows']}
    must(set(expected)==set(SCOPES),'SCOPES')
    must(type(reply)==dict and set(reply)=={'view','visual','rows'} and type(reply['visual'])==str and
         bool(reply['visual'].strip()) and type(reply['rows'])==list,'RESPONSE')
    rows=[]
    for row in reply['rows']:
        must(type(row)==list and len(row)==4,'ROW')
        k,s,obs,r=row
        rows.append(dict(zip(FIELDS,(k,s,[obs],r))))
    result=coverage(expected,rows,seen)
    machine=findings(path)
    flags=set(machine['flags'])|set(result['flags'])
    ok=result['status']=='REVIEW' and not flags and not machine['issues'] and not machine['auxiliary']
    return dict(status='REVIEW' if ok else 'HOLD',approved=False,coverage=result,flags=sorted(flags),program=machine,
                rows=rows,view=reply['view'],visual=reply['visual'],revision=revision)
def receipt(root,stream):
    rev=status(root)['revision'];p=current(root);data=matrix(p,rev)
    records=[loads(s) for s in Path(stream).read_text('utf-8-sig').splitlines() if s.strip()]
    init=next(m for m in records if m.get('subtype')=='init')
    final=records[-1];calls={};results=set();images=set();events={};details=set();problems=[]
    must(init['model']=='claude-opus-5-6' and init['tools'] and all(t.startswith('mcp__cad__') for t in init['tools']),'SESSION')
    must(final['type']=='result' and not final['is_error'] and init['session_id']==final['session_id'],'INCOMPLETE_SESSION')
    must(set(final['modelUsage'])=={init['model']},'PROVIDER')
    from engine180 import catalog
    safe={t['name'] for t in catalog() if not t.get('hiddenForBlind')}
    for block in records:
        if block['type'] not in ('assistant','user'):continue
        must(block['session_id']==init['session_id'],'MIXED_SESSIONS')
        for msg in block['message']['content']:
            if not isinstance(msg,dict):continue
            if msg['type']=='tool_use':
                must(msg['name'] in init['tools'] and msg['id'] not in calls,'INVALID_CALL')
                target=msg['name'].split('__')[-1];args=msg['input']
                if target=='call_tool':target,args=args.get('name'),args.get('arguments',{})
                calls[msg['id']]=(target,args)
            if msg['type']!='tool_result':continue
            i=msg['tool_use_id'];must(i in calls and i not in results,'REPLAY');results.add(i)
            target,args=calls[i];value=msg['content']
            if msg.get('is_error'):problems.append(target);continue
            if target in ('search_tools','describe_tool'):continue
            must(target in safe,'NONBLIND_ACCESS')
            if target=='review_matrix':
                must(loads(value)==data,'WRONG_DRAWING')
                for _,scope,ids,values in data['rows']:
                    for eid in ids:events[eid]=dict(scope=scope,revision=rev)
            elif target=='view_crop':
                must(any(v['type']=='image' and base64.b64decode(v['source']['data']).startswith(b'\x89PNG') for v in value),'NO_IMAGE')
                images.add(args['view'])
            elif target!='window_crop':details.add(target)
    answer=final['result'].strip()
    if answer.startswith('```json') and answer.endswith('```'):answer=answer[7:-3]
    reply=loads(answer)
    must(reply.get('view') in images and details and calls.keys()==results,'INCOMPLETE_OBSERVATION')
    result=reconcile(p,rev,reply,events)
    m=final['modelUsage'][init['model']]
    result.update(calls=len(calls),extra=sorted(details),images=sorted(images),failed_calls=problems,
        model=init['model'],usage={k:m.get(k,0) for k in ('inputTokens','cacheCreationInputTokens','cacheReadInputTokens','outputTokens','thinkingTokens')})
    must(status(root)['revision']==rev,'STALE')
    return result
