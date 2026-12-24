"""Generate or recheck the two process sheets from a pinned design and route."""
from pathlib import Path
import argparse,sys
from native14 import write
from process162 import compile_case,load,need
from process162draw import render
from process162check import check_sheet


def verify(case,root,profile,digest):
    flow=compile_case(case,digest)
    sheets=[check_sheet(case,root/str(n),profile,n,digest) for n in [1,2]]
    need(sheets[0]['roles']=={'PROC':9,'SET':2,'FINAL':5} and
         sheets[1]['roles']=={'CHECK':1,'FINAL':10,'PROC':2,'PAIR':1,'REF':2},'STAGE_COVERAGE')
    need(compile_case(case,digest)==flow,'INPUT_CHANGED')
    return dict(status='REVIEW',approved=False,profile=profile,route=digest,sequence=flow['sequence'],
                owners=flow['assignments'],stock_mm=flow['stock_mm'],pages=sheets)


def run(case,root,profile,digest,dll):
    need(not root.exists(),'FRESH_OUTPUT_REQUIRED')
    root.mkdir(parents=True)
    try:
        compile_case(case,digest)
        for n in (1,2):render(case,profile,root/str(n),digest,dll,n)
        report=verify(case,root,profile,digest)
        write(root/'status.json',report)
        return report
    except Exception as exc:
        write(root/'status.json',dict(status='HOLD',approved=False,reason=str(exc)[:220]))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',type=Path)
    parser.add_argument('--profile',required=True,choices=[x+'-M' for x in ['CN','ISO','EN','DE','UK','US','JP']])
    parser.add_argument('--approved',required=True,help='SHA-256 of the independently authorized route.json')
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--dll',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    if args.verify:
        report=verify(args.case,args.out,args.profile,args.approved)
        need(report==load(args.out/'status.json'),'ARTIFACT_CHANGED')
    else:
        if not args.dll:parser.error('--dll is required for drawing')
        report=run(args.case,args.out,args.profile,args.approved,args.dll)
    print('REVIEW',args.out,'states=',len(report['pages']),'stock=',report['stock_mm'])
