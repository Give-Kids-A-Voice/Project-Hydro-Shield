
import os as _o, sys as _s
REPO = _o.path.abspath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..'))
AER = _o.path.join(REPO, 'scripts', 'aerial')
if len(_s.argv) > 1 and _o.path.isdir(_s.argv[1]): _s.argv[1] = _o.path.abspath(_s.argv[1])  # model dir
WORK = _o.environ.get('HS_WORK', _o.path.expanduser('~/hs-aerial-work')); _o.makedirs(WORK, exist_ok=True)
import json,subprocess,math,random,sys
sys.path.insert(0,_o.path.dirname(_o.path.abspath(__file__))); import chips
import os; os.chdir(REPO)
files=subprocess.run(['git','diff','--name-only','--','docs/data/pools'],capture_output=True,text=True).stdout.split()
old_air=[];new_air=[];bad=0
for f in files:
  o=json.loads(subprocess.run(['git','show','HEAD:'+f],capture_output=True,text=True).stdout or '[]'); n=json.load(open(f))
  if [p for p in o if not(len(p)>2 and p[2]=='air')]!=[p for p in n if not(len(p)>2 and p[2]=='air')]: bad+=1
  old_air+=[p for p in o if len(p)>2 and p[2]=='air']; new_air+=[p for p in n if len(p)>2 and p[2]=='air']
d=lambda a,b: math.hypot((a[0]-b[0])*110574,(a[1]-b[1])*99000)
gone=[p for p in old_air if not any(d(p,q)<15 for q in new_air)]
added=[q for q in new_air if not any(d(p,q)<15 for p in old_air)]
print(len(files),'files; non-air changed in',bad,'| old',len(old_air),'new',len(new_air),'dropped',len(gone),'added',len(added))
json.dump({'gone':gone,'added':added},open(WORK + '/diff.json','w'))
if '--nosheet' in sys.argv: sys.exit()
os.chdir(WORK); random.seed(2)
chips.sheet(gone[:48] if len(gone)<=48 else random.sample(gone,48),'gone_fl.png',[2023,2025])
chips.sheet(added if len(added)<=48 else random.sample(added,48),'added_fl.png',[2025])
