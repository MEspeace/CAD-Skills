"""Local entry for the shared model and drawing review service."""
from pathlib import Path
import sys
if __name__=='__main__':
    root=Path(__file__).resolve().parents[2]
    scripts=root/'cad/cad-draw-2d/scripts'
    if not (scripts/'review181.py').is_file():raise SystemExit('HOLD: complete local suite required')
    sys.path.insert(0,str(scripts))
    from review181 import main
    raise SystemExit(main())
