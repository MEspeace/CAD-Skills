"""Match a repaired snapshot to the clean specimen for scoring only. Never used in proposals."""
from review190.ledger import read,write,require,file_hash
from review190.run import capture
from score180 import pixels
from pathlib import Path
import sys,traceback
h=Path(sys.argv[1]);sel=read(h/'draw/selection.json')['selected']
for clean,k in zip(sel[0::3],sel[1::3]):
    try:
        base=next(h/x/k for x in ['retry','repair'] if (h/x/k/'verified').exists())
        ticket=read(base/'ticket.json');p=base/'verified'
        require(ticket['restore']['snapshot']==ticket['before']['snapshot'] and ticket['result']['evidence']['dwg']==file_hash(p/'sheet.dwg'),'ROLLBACK')
        target=h/'post'/k
        if not target.exists():capture(p,target,contract=p/'contract.json',step=p/'model.step',skip_projection=True)
        result=pixels(h/'draw/cases'/clean/'native',p)
        write(h/'pixelcheck'/(k+'.json'),result)
        print(k,result,flush=True)
    except Exception:traceback.print_exc()
