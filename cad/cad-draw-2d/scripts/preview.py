"""Plot the actual DXF to a local SVG thumbnail. Not a calibrated paper plot."""
import sys
from pathlib import Path
import ezdxf
from ezdxf.addons.drawing import Frontend,RenderContext,svg,layout,config
def view(source):
    doc=ezdxf.readfile(source)
    # Use a legible local fallback for thin SHX display in the thumbnail only.
    import os
    if os.name=='nt':
        fontdir=Path(os.environ.get('WINDIR',''))/'Fonts'
        for font in ('msyh.ttc','arial.ttf'):
            if (fontdir/font).is_file():
                doc.styles.get('Standard').dxf.font=font
                break
    b=svg.SVGBackend()
    mode=config.Configuration(background_policy=config.BackgroundPolicy.WHITE,color_policy=config.ColorPolicy.BLACK)
    Frontend(RenderContext(doc),b,config=mode).draw_layout(doc.modelspace(),finalize=True)
    return b.get_string(layout.Page(280,190,layout.Units.mm,margins=layout.Margins.all(9)),xml_declaration=False)
if __name__=='__main__':
    source,target=map(Path,sys.argv[1:])
    vector=view(source)
    with target.open('x',encoding='utf8') as out:out.write(vector)
