"""Continuous dash phase for generated HLR chains. Never applied to user's DWG."""
from collections import defaultdict
import numpy as np
import shapely as sh

def sequence(rows,events=None):
    # Input is in model mm. Exact endpoints only, never bridge near misses.
    groups=defaultdict(list);worst=0;merged=0
    for xy in rows:
        p=np.asarray(xy);key=tuple(sorted((tuple(p[0]),tuple(p[-1]))))
        peers=groups[key]
        if 0<np.linalg.norm(p[0]-p[-1])<=.5 and len(peers)==1:
            q=peers[0]
            if min(len(p),len(q))==2 and len(p)!=len(q):
                a,b=sh.LineString(p),sh.LineString(q);error=a.hausdorff_distance(b)
                if error<=.0005 and abs(a.length-b.length)<.00005 and max(a.length,b.length)<=.501:
                    # Identical boundaries at the documented HLR chord resolution.
                    # Keep the sampled curve over its endpoint chord.
                    peers[0]=p if len(p)>len(q) else q
                    worst=max(worst,error);merged+=1;continue
        peers.append(p)
    if not groups:return []
    original=[p for batch in groups.values() for p in batch]
    lines=sh.MultiLineString(original);result=sh.line_merge(lines)
    out=[np.asarray(p.coords) for p in sh.get_parts(result)]
    if abs(lines.length-result.length)>max(1e-8,1e-10*lines.length):raise ValueError('DASH_JOIN_LOSS')
    if events is not None:events.append(dict(role='HIDDEN_DASH',merged_chords=merged,max_deviation_mm=worst,
        chains=len(out),source_paths=len(original)+merged))
    return out
