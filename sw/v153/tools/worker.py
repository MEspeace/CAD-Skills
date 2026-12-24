from native_gap import *
import contextlib
for raw in sys.stdin:
 try:
  req=json.loads(raw)
  home=Path(req['dir'])
  j={'name':home.name}
  with contextlib.redirect_stdout(sys.stderr):
   if req['op']=='plan':
    fresh=candidate((home.parent,j),True)
    write(home/'proposals.json',fresh)
   else:
    fresh=read(home/'proposals.json')
    verify((home.parent,home.parent,fresh))
  print('OK',flush=True)
 except Exception:
  import traceback;traceback.print_exc(file=sys.stderr)
  print('HOLD',flush=True)
