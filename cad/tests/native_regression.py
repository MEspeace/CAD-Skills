"""Optional Windows integration test on the supplied fixtures. Fresh output only."""
import argparse,copy,json,sys
from pathlib import Path
import ezdxf
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad-draw-2d/scripts'))
from native14 import backend,read,write
from inspect14 import audit

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('parts',type=Path,help='studio output for the offset housing')
    cli.add_argument('assembly',type=Path,help='studio output for the bench rig')
    cli.add_argument('--out',required=True,type=Path)
    cli.add_argument('--dll',type=Path)
    args=cli.parse_args()
    args.out.mkdir(exist_ok=False,parents=True)
    summary={}
    for which in ['display','swap','scale','config','quantities','continuation']:
        model=which in ['display','swap','scale']
        source=(args.parts if model else args.assembly)/('page-02' if which=='continuation' else 'page-01')
        original=source/'input.dxf'; expected=read(source/'expected.json')
        if audit(original,expected,source/'native')['issues']:raise ValueError('invalid control '+str(source))
        temp=args.out/which;temp.mkdir()
        drawing=ezdxf.readfile(original)
        plan=copy.deepcopy(expected['native'])
        controls=plan['rows']
        if model:
            dims={d.get_xdata('CAD2D')[0].value:d for d in drawing.modelspace().query('DIMENSION')}
            text=[next(e for e in dims[k].get_geometry_block() if e.dxftype()=='MTEXT') for k in ('size0','size1')]
            if which=='display':
                text[0].dxf.text='999.99'
                want=['DIM_TEXT:size0']
            elif which=='swap':
                text[0].dxf.text,text[1].dxf.text=text[1].dxf.text,text[0].dxf.text
                want=['DIM_TEXT:size0','DIM_TEXT:size1']
            else:
                style=dims['size0'].override();style['dimlfac']=2.;style.commit()
                text[0].dxf.text='300.5'
                want=['DISPLAY_STYLE:size0']
        elif which=='config':
            controls[4][3],controls[8][3]=controls[8][3],controls[4][3]
            want=['BOM_SOURCE:3:configuration','BOM_SOURCE:7:configuration']
        elif which=='quantities':
            controls[4][-1],controls[7][-1]=controls[7][-1],controls[4][-1]
            want=['BOM_SOURCE:3:qty','BOM_SOURCE:6:qty']
        else:
            controls[2][3]='Other'
            want=['BOM_SOURCE:20:configuration']
        altered=temp/'changed.dxf';drawing.saveas(altered)
        rows=backend(altered,temp/'native',plan,args.dll)
        result=audit(original,expected,temp/'native')
        observed=[(r['measure'],r['values']) for r in rows if r['kind']=='DIM']
        missing=[k for k in want if k not in result['issues']]
        print(which,observed,result['issues'],'missing',missing,flush=True)
        summary[which]={'expected':want,'observed':observed,'issues':result['issues'],'missing':missing}
        write(temp/'review.json',result)
    write(args.out/'results.json',summary)
    if any(row['missing'] for row in summary.values()):raise SystemExit('missing expected discrepancy')
if __name__=='__main__':main()
