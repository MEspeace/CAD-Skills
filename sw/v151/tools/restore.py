"""Review-only restoration of short collinear intervals with independent B-rep support."""
import shapely as sh
import numpy as np,math
from collections import defaultdict
from silhouette import check,compare,decompose
def proposals(expected,actual):
    """Only restore exact horizontal/vertical interior breaks up to 1 mm on paper.
    The finite segment must be flanked on both sides in the current drawing.
    A tolerance is only used for classifying coincident, axis-parallel supports.
    """
    def bins(paths):
        out=defaultdict(list)
        for line in paths:
            lo=np.array(line.bounds[:2]);hi=np.array(line.bounds[2:])
            axis=int(np.argmax(hi-lo));other=1-axis
            if hi[axis]-lo[axis]>.001 and hi[other]-lo[other]<1e-7:
                out[(axis,round(float(lo[other]),6))].append((float(lo[axis]),float(hi[axis])))
        return out
    ref=bins(expected)
    candidates=[]
    for (a,coord),ranges in bins(actual).items():
        ext=ref.get((a,coord))
        if not ext:continue
        merged=[]
        for lo,hi in sorted(ext):
            if merged and lo<=merged[-1][1]+1e-6:merged[-1][1]=max(merged[-1][1],hi)
            else:merged.append([lo,hi])
        end=None
        for left,right in sorted(ranges):
            if end is not None and .01<left-end<=1.:
                # The union of exact projected supports must span the entire gap.
                if any(lo<=end+1e-6 and hi>=left-1e-6 for lo,hi in merged):
                    start=(end,coord) if a==0 else (coord,end)
                    stop=(left,coord) if a==0 else (coord,left)
                    candidates.append((start,stop))
            end=max(right,end if end is not None else right)
    return candidates
def propose(doc,views,refs,output):
    factor=25.4 if doc.units==1 else 1
    drawn=decompose(doc,views);ops=[]
    for i,projection in refs.items():
        for start,stop in proposals(projection[0],drawn[i][0]):
            e=doc.modelspace().add_line(np.array(start)/factor,np.array(stop)/factor,dxfattribs={'layer':'0','linetype':'Continuous'})
            ops.append(dict(view=i,handle=e.dxf.handle,start=start,end=stop,mm=math.dist(start,stop)))
    check(ops,'untraceable geometry gap')
    trial=decompose(doc,views)
    for i,ref in refs.items():
        differences=compare(ref,trial[i],views[i]['mode'])
        check(all(not v[1] for v in differences.values()),'conflicting geometry after restoration '+str(differences))
    check(not output.exists(),'refuse overwrite')
    doc.saveas(output)
    reopened=decompose(output,views)
    for i,ref in refs.items():
        check(not proposals(ref[0],reopened[i][0]),'non-idempotent repair')
        check(all(not v[1] for v in compare(ref,reopened[i],views[i]['mode']).values()),'failed to reopen')
    return ops
