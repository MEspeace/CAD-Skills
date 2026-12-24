"""Create the optional review frame and check the serialized document, in CAD units."""
import math,re
from cn_mechanical import patterns,profile_options,plotted_height
def frame(E,p,s,paper,factor):
    c=profile_options(p)
    if not c.get('frame'):return
    option=c['frame']
    x,y=[i*factor for i in option['origin']]
    w,h=s['sheet_mm']
    if option['orientation']=='portrait':w,h=h,w
    left,bot,right,top=s['margins_mm']
    def point(a,b):return [x+a*paper,y+b*paper]
    def add(key,k,layer,**kw):
        name='cnm.'+key
        E[name]=dict(id=name,type=k,layer=layer,**kw)
    def box(key,a,b,u,v,layer):
        add(key,'polyline',layer,points=[point(a,b),point(u,b),point(u,v),point(a,v)],closed=True)
    def text(key,a,b,value,maxlen):
        size=plotted_height(s,value)
        if not value.isprintable() or '%%' in value or '%<' in value or sum(1 if ord(ch)>255 else .74 for ch in value)*size>maxlen:
            raise ValueError('CN_TITLE_SPACE:'+key)
        add(key,'text','text',p=point(a,b),height=size*paper,angle=0,value=value)
    box('page',0,0,w,h,'fine')
    box('border',left,bot,w-right,h-top,'frame')
    # Compact review cartouche. Uses the same right and bottom boundaries as the frame.
    a=w-right-168;b=bot
    if a<left:raise ValueError('CN_FRAME_TOO_SMALL')
    add('top','line','frame',p=point(a,b+40),q=point(w-right,b+40))
    add('left','line','frame',p=point(a,b),q=point(a,b+40))
    add('col','line','fine',p=point(a+95,b),q=point(a+95,b+40))
    for i,v in enumerate([13,26]):add('row'+str(i),'line','fine',p=point(a,b+v),q=point(w-right,b+v))
    text('title',a+3,b+30,c.get('name') or 'PENDING',89)
    text('id',a+3,b+17,c.get('drawing_number') or 'PENDING',89)
    text('status',a+3,b+4,'REVIEW / CN-M',89)
    text('rev',a+98,b+30,'REV '+str(c.get('revision') or '?'),66)
    text('scale',a+98,b+17,p['scale']+'  '+p.get('output_unit',p['unit']),66)
    value=p['sheet']+'   '+str(c.get('sheet_index','?'))+'/'+str(c.get('sheets','?'))
    text('page_id',a+98,b+4,value,66)
def inspect_doc(doc,p,s,paper,issues):
    if abs(doc.header.get('$LTSCALE',1)-paper)>1e-7:issues.append('CN_LTSCALE')
    for typ,pattern in patterns(s['line_mm'][1]).items():
        if typ not in doc.linetypes:continue
        tags=doc.linetypes.get(typ).pattern_tags.tags
        values=[t.value for t in tags if t.code in (40,49)]
        if len(values)!=len(pattern) or any(abs(a-b)>1e-7 for a,b in zip(values,pattern)):issues.append('CN_PATTERN:'+typ)
    if not profile_options(p).get('frame'):return
    from ezdxf import bbox
    lookup={o.get_xdata('CAD2D')[0].value:o for o in doc.modelspace() if o.has_xdata('CAD2D')}
    if not all(n in lookup for n in ('cnm.border','cnm.top','cnm.left')):return
    border=bbox.extents([lookup['cnm.border']]);cart=bbox.extents([lookup['cnm.top'],lookup['cnm.left']])
    if not border.has_data or not cart.has_data:issues.append('CN_FRAME_EXTENTS');return
    for key,o in lookup.items():
        if key.startswith('cnm.'):continue
        # Text and dimension boxes depend on installed font metrics.
        bounds=bbox.extents([o])
        if not bounds.has_data:issues.append('CN_NO_BOUNDS:'+key);continue
        if any(bounds.extmin[j]<border.extmin[j]-1e-6 or bounds.extmax[j]>border.extmax[j]+1e-6 for j in (0,1)):
            issues.append('CN_OUTSIDE_FRAME:'+key)
        if bounds.extmax.x>cart.extmin.x and bounds.extmin.y<cart.extmax.y and bounds.extmin.x<cart.extmax.x and bounds.extmax.y>cart.extmin.y:
            issues.append('CN_TITLE_KEEP_OUT:'+key)
