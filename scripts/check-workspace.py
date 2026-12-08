from pathlib import Path
import tempfile,subprocess,shutil,yaml,ast,json
r=Path(__file__).resolve().parents[2];a=r/'Taskflow-CICD';g=r/'Taskflow-GitOps'
for p in r.rglob('*.py'):ast.parse(p.read_text())
for p in r.rglob('*.js'):subprocess.run(['node','--check',str(p)],check=True)
for p in a.glob('scripts/*.sh'):subprocess.run(['bash','-n',str(p)],check=True)
for p in r.rglob('*.yaml'):
 if 'templates' not in p.parts:yaml.safe_load(p.read_text())
for p in r.rglob('*.yml'):yaml.safe_load(p.read_text())
for p in r.rglob('*.json'):json.loads(p.read_text())
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp); remote=t/'remote'; local=t/'gitops'; source=t/'source';source.mkdir();shutil.copytree(g,local)
 def git(c,*args):return subprocess.check_output(['git','-C',str(c),*args],text=True).strip()
 for d in [source,local]:
  git(d,'init','-b','main');git(d,'config','user.email','test@example.invalid');git(d,'config','user.name','test');git(d,'add','.');git(d,'commit','--allow-empty','-m','init')
 sha=git(source,'rev-parse','HEAD');subprocess.run(['git','clone','--bare',str(local),str(remote)],check=True);git(local,'remote','add','origin',str(remote))
 def run(*args,ok=True):
  p=subprocess.run(['python',str(a/'scripts/gitops.py'),'--repo',str(local),*args],cwd=source,capture_output=True,text=True);assert (p.returncode==0)==ok,p.stderr
 for s in ['frontend','task-service','analytics-service']:run('update','--service',s,'--image','registry.example/docker-local/taskflow-'+s,'--tag',sha,'--digest','sha256:'+'a'*64)
 rev=git(local,'rev-parse','HEAD');run('prepare','--version','1.1.0','--revision',rev,'--source-sha',sha);run('prepare','--version','1.1.0','--revision',rev,'--source-sha',sha,ok=False);run('promote','--version','1.1.0','--env','prod',ok=False)
 for e in ['qa','preprod','prod']:run('promote','--version','1.1.0','--env',e)
 run('rollback','--version','1.1.0','--env','qa')
print('PASS: Python/JS syntax, Bash syntax, non-template YAML and JSON parsing; local Git release update, prepare, duplicate rejection, out-of-order rejection, promotion, rollback.')
