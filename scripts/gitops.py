import argparse, pathlib, re, subprocess, os, yaml
SERVICES = ('frontend','task-service','analytics-service')
ENVS = ('dev','qa','preprod','prod')
p = argparse.ArgumentParser()
p.add_argument('action', choices=['update','prepare','promote','rollback'])
p.add_argument('--repo', default='gitops'); p.add_argument('--service', choices=SERVICES)
p.add_argument('--image'); p.add_argument('--tag'); p.add_argument('--digest'); p.add_argument('--version'); p.add_argument('--revision'); p.add_argument('--source-sha'); p.add_argument('--env', choices=ENVS)
x=p.parse_args(); root=pathlib.Path(x.repo).resolve()
def git(*args): return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()
def load(path): return yaml.safe_load(path.read_text())
def save(path,data): path.parent.mkdir(parents=True,exist_ok=True); path.write_text(yaml.safe_dump(data,sort_keys=False))
def path(e,s): return root/'helm/environments'/e/f'{s}-values.yaml'
def check(image):
    if not re.fullmatch(r'[a-zA-Z0-9.-]+(?::[0-9]+)?/[a-zA-Z0-9._/-]+',image['repository']) or not re.fullmatch(r'[a-f0-9]{40}',image['tag']) or not re.fullmatch(r'sha256:[a-f0-9]{64}',image['digest']): raise ValueError('Invalid image reference')
if x.action != 'update' and not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',x.version or ''): p.error('version required')
for attempt in range(5):
    git('fetch','origin','main'); git('reset','--hard','origin/main') # dedicated disposable checkout only
    if x.action=='update':
        image={'repository':x.image,'tag':x.tag,'digest':x.digest}; check(image)
        f=path('dev',x.service); v=load(f); v['image']=image; save(f,v)
    elif x.action=='prepare':
        if not re.fullmatch('[a-f0-9]{40}',x.revision or '') or not re.fullmatch('[a-f0-9]{40}',x.source_sha or ''): p.error('full revisions required')
        git('merge-base','--is-ancestor',x.revision,'HEAD')
        f=root/'releases'/f'{x.version}.yaml'
        if f.exists(): raise ValueError('Release already exists')
        images={s:yaml.safe_load(git('show',f'{x.revision}:helm/environments/dev/{s}-values.yaml'))['image'] for s in SERVICES}
        for image in images.values():
            check(image)
            subprocess.run(['git','merge-base','--is-ancestor',image['tag'],x.source_sha],check=True)
        save(f,{'release':x.version,'sourceSHA':x.source_sha,'gitopsRevision':x.revision,'images':images})
    else:
        if x.env not in ENVS[1:]: p.error('target must be qa/preprod/prod')
        snap=load(root/'releases'/f'{x.version}.yaml'); images=snap['images']
        for s in SERVICES: check(images[s])
        if x.action=='promote' and x.env!='qa':
            prev=ENVS[ENVS.index(x.env)-1]
            for s in SERVICES:
                if load(path(prev,s))['image']!=images[s]: raise ValueError(f'{prev} does not match release')
        for s in SERVICES:
            f=path(x.env,s); v=load(f); v['image']=images[s]; save(f,v)
        save(root/'helm/environments'/x.env/'release-record.yaml',{'release':x.version,'operation':x.action})
    git('add','helm/environments','releases')
    if not git('status','--porcelain'): break
    git('commit','-m',f'TaskFlow {x.action} {x.version or x.service} {x.env or ""}')
    if subprocess.run(['git','-C',str(root),'push','origin','HEAD:main']).returncode==0: break
else: raise RuntimeError('GitOps push retries exhausted')
