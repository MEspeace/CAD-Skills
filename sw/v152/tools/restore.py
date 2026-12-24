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
