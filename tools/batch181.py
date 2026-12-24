from pathlib import Path
import traceback,json,sys
from review190.run import case,capture
h=Path(sys.argv[1]);mode=sys.argv[2]
if mode=='foreign':
    jobs=[x.parent for x in sorted((h/'foreign').glob('*/*/sheet.pdf')) if x.parent.name in ('clean','duplicate','removed')]
else:jobs=[x.parent for x in sorted((h/'draw/cases').glob('*/ready.json'))]
if len(sys.argv)>3:jobs=[j for j in jobs if j.name in sys.argv[3:]]
for job in jobs:
    out=h/mode/((job.parent.name+'-'+job.name) if mode=='foreign' else job.name)
    if (out/'report.json').exists():continue
    if out.exists():out=out.with_name(out.name+'-retry')
    try:
        if mode=='foreign':r=capture(job,out)
        else:r=case(job,out,skip_projection=mode=='sheets',blind=mode=='inferred')
        print(job.name,r['checks'],r['status'],len(r['flags']),r['flags'][:5],len(r['unknown']),r['unknown'][:3],r['notes'][:4],flush=True)
    except Exception:traceback.print_exc()
