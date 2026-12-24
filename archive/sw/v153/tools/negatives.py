from report_cycle import *
import copy
def negative(root):
 cases=[]
 for k in range(3):
  rev=root/'cycle/Gear-CN-M'/('step'+str(k));target=read(rev/'proposals.json')['gaps']
  out=read(rev/'after.json');base=read(rev/'before.json')
  def verify(doc):
   check(len(doc['views'])==len(base['views']) and doc['unit']==base['unit'],'revision or unit mismatch')
   for a,b in zip(doc['views'],base['views']):
    check(a['view']==b['view'] and a['configuration']==b['configuration'],'configuration or view mismatch')
    check(a['dims']==b['dims'],'display mismatch')
    check(np.max(abs(np.subtract(a['transform'],b['transform'])))<1.e-9,'changed frame')
   actual=drawn_marks(doc)
   expect=np.array([[*q['start'],*q['end']] for q in target])
   check(len(expect)==len(actual),'incomplete or extra')
   diff=np.max(abs(expect[:,None,:]-actual[None,:,:]),axis=2)
   check(np.max(diff.min(axis=1))<1e-5 and len(set(np.argmin(diff,axis=1)))==len(target),'duplicate or shifted')
  verify(out)
  for n,op in [
   ('drop endpoint',lambda a:a['views'][1]['segments'].pop()),
   ('double stroke',lambda a:a['views'][1]['segments'].append(a['views'][1]['segments'][0])),
   ('shift endpoint',lambda a:a['views'][1]['segments'][0]['start'].__setitem__(0,.1)),
   ('old display',lambda a:a['views'][1]['dims'][0].update(text=['99'])),
   ('unit',lambda a:a.update(unit=99)),
   ('configuration',lambda a:a['views'][2].update(configuration='NEW')),
   ('frame',lambda a:a['views'][2]['transform'].__setitem__(9,1.)),
   ('duplicate instead',lambda a:a['views'][1]['segments'].__setitem__(0,a['views'][1]['segments'][-1]))]:
    trial=copy.deepcopy(out);op(trial)
    try:verify(trial)
    except ValueError as e:cases.append(dict(revision=k,case=n,reason=str(e)))
    else:raise AssertionError(n)
 check(len(cases)==24,'case count')
 print('readback mutation controls',len(cases),flush=True)
 result=dict(clean=3,cases=cases)
 (root/'cycle/probes.json').write_text(json.dumps(result,indent=1),'utf8')
if __name__=='__main__':negative(Path(sys.argv[1]))
