"""Observe a trusted, closed gear document. Each change is handled in a new folder."""
import time,hashlib,json,sys,os,subprocess,argparse
from pathlib import Path
from report_cycle import audit
def fingerprint(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
def check_source(f,manifest,j):
 dr=f.with_suffix('.SLDDRW');rec=f.parent/'after.json'
 if j['drawing_hash']!=fingerprint(dr) or j['record_hash']!=fingerprint(rec):
  raise ValueError('drawing or verified segment map changed, inspect before updating')
 if f.suffix.lower()!='.sldprt' or not f.is_file():raise ValueError('local SLDPRT required')
 return fingerprint(f)
def running():
 r=subprocess.run(['tasklist.exe','/FI','IMAGENAME eq SLDWORKS.exe','/NH','/FO','CSV'],capture_output=True,check=True)
 return b'sldworks.exe' in r.stdout.lower()
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('manifest',type=Path);ap.add_argument('name')
 ap.add_argument('--once',action='store_true',help='check once and exit')
 ap.add_argument('--refresh',action='store_true',help='recompute even if unchanged')
 args=ap.parse_args()
 manifest=args.manifest.resolve(strict=True)
 source=[j for j in json.loads(manifest.read_text('utf-8-sig')) if j['name']==args.name]
 if len(source)!=1:raise ValueError('unique job required')
 j=source[0];f=(manifest.parent/j['source']).resolve(strict=True)
 worker=Path(__file__).resolve().parent
 last=None if args.refresh else j['model_hash']
 while True:
  if running():
   if args.once:raise RuntimeError('busy SOLIDWORKS, cannot use user session')
   time.sleep(4);continue
  new=check_source(f,manifest,j)
  if new!=last:
   time.sleep(2)
   if running() or new!=check_source(f,manifest,j):
    if args.once:raise RuntimeError('unstable revision')
    continue
   base=Path.cwd()/('refresh_'+time.strftime('%Y%m%d_%H%M%S')+'_'+new[:8])
   base.mkdir()
   job=dict(j,model_hash=new,source=str(f),stages=[0])
   p=base/'current.json';p.write_text(json.dumps([job],ensure_ascii=False),'utf8')
   subprocess.run([worker/'run/Native.exe','checked','cycle',p,sys.executable,worker/'worker.py',args.name],cwd=base,check=True)
   out=base/'checked'
   audit(out,p)
   if new!=check_source(f,manifest,j):raise RuntimeError('changed again while processing')
   (base/'READY.txt').write_text('Verified copy for review, source SHA-256 '+new,'utf8')
   print('READY',out/args.name/'step0',flush=True);last=new
  elif args.once:print('UNCHANGED',new)
  if args.once:return
  time.sleep(3)
if __name__=='__main__':main()
