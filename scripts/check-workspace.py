"""Check source/GitOps consistency without calling AWS, Jenkins or Kubernetes."""
from pathlib import Path
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import yaml

root = Path(__file__).resolve().parents[2]
source = root / 'Taskflow-CICD'
gitops = root / 'Taskflow-GitOps'
services = ('frontend', 'task-service', 'analytics-service')
envs = ('dev', 'qa', 'preprod', 'prod')
ignored = {'.git', '.terraform', '.venv', '.gitops-venv', '.release-venv',
           'node_modules', '__pycache__', '.pytest_cache', 'gitops'}

def walk(folder):
    for current, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in ignored]
        for name in files:
            yield Path(current) / name

def git(cwd, *args):
    return subprocess.check_output(['git', '-C', str(cwd), *args], text=True).strip()

def load(path):
    return yaml.safe_load(path.read_text())

def check_image(image):
    assert re.fullmatch('[a-f0-9]{40}', image['tag']), image
    assert re.fullmatch('sha256:[a-f0-9]{64}', image['digest']), image

for p in walk(source):
    if p.suffix == '.py':
        ast.parse(p.read_text(), filename=str(p))
    if p.suffix == '.js':
        subprocess.run(['node', '--check', str(p)], check=True)
    if p.suffix == '.sh':
        subprocess.run(['bash', '-n', str(p)], check=True)
    if p.suffix in ('.yaml', '.yml') and 'templates' not in p.parts:
        load(p)
    if p.suffix == '.json':
        json.loads(p.read_text())

assert not (source / 'helm').exists() and not (source / 'argocd').exists()
assert not (source / '.github/workflows').exists()

for p in walk(gitops):
    if p.suffix in ('.yaml', '.yml') and 'templates' not in p.parts:
        load(p)
    if p.suffix == '.json':
        json.loads(p.read_text())

for e in envs:
    for s in services:
        v = load(gitops / 'helm/environments' / e / f'{s}-values.yaml')
        check_image(v['image'])
        assert v['monitoring']['enabled'] is True
        if s == 'task-service':
            assert v['replicaCount'] == 1
        app = load(gitops / 'argocd' / e / f'{s}-app.yaml')['spec']
        assert app['source']['targetRevision'] == 'main'
        assert app['source']['path'] == f'helm/charts/{s}'
        assert app['destination']['namespace'] == 'taskflow-' + e
        assert app['source']['helm']['valueFiles'] == [f'../../environments/{e}/{s}-values.yaml']
        assert (gitops / app['source']['path'] / 'Chart.yaml').is_file()
        record = gitops / 'helm/environments' / e / 'release-record.yaml'
        if record.exists():
            snapshot = load(gitops / 'releases' / (load(record)['release'] + '.yaml'))
            assert v['image'] == snapshot['images'][s]
    common = load(gitops / 'argocd' / e / 'common-app.yaml')['spec']
    assert common['source']['targetRevision'] == 'main'
    assert (gitops / common['source']['path']).is_dir()
    assert common['destination']['namespace'] == 'taskflow-' + e

# Run the actual release script against isolated fixtures and an isolated bare remote.
with tempfile.TemporaryDirectory() as temp:
    t = Path(temp)
    local, remote, apprepo = t/'gitops', t/'remote', t/'source'
    apprepo.mkdir()
    shutil.copytree(gitops, local, ignore=shutil.ignore_patterns(*ignored))
    # Start with clean release fixtures, not existing production snapshots.
    for p in (local/'releases').glob('*.yaml'):
        p.unlink()
    for p in (local/'helm/environments').glob('*/release-record.yaml'):
        p.unlink()
    for d in (apprepo, local):
        git(d, 'init', '-b', 'main')
        git(d, 'config', 'user.name', 'TaskFlow fixture')
        git(d, 'config', 'user.email', 'test@example.invalid')
        git(d, 'add', '.')
        git(d, 'commit', '--allow-empty', '-m', 'init')
    git(local, 'clone', '--bare', str(local), str(remote))
    git(local, 'remote', 'add', 'origin', str(remote))

    def run(*args, ok=True):
        p = subprocess.run([sys.executable, str(source/'scripts/gitops.py'),
                            '--repo', str(local), *args], cwd=apprepo,
                           capture_output=True, text=True)
        assert (p.returncode == 0) == ok, p.stdout + p.stderr

    def prepare(version, hexchar):
        sha = git(apprepo, 'rev-parse', 'HEAD')
        for s in services:
            run('update', '--service', s, '--image', 'registry.example/taskflow-'+s,
                '--tag', sha, '--digest', 'sha256:'+hexchar*64)
        revision = git(local, 'rev-parse', 'HEAD')
        run('prepare', '--version', version, '--revision', revision, '--source-sha', sha)
        run('prepare', '--version', version, '--revision', revision, '--source-sha', sha, ok=False)
        run('promote', '--version', version, '--env', 'prod', ok=False)
        for e in ('qa', 'preprod', 'prod'):
            run('promote', '--version', version, '--env', e)

    prepare('9.0.0', 'a')
    git(apprepo, 'commit', '--allow-empty', '-m', 'next version')
    prepare('9.0.1', 'b')
    run('rollback', '--version', '9.0.0', '--env', 'prod')
    for s in services:
        assert load(local/'helm/environments/prod'/f'{s}-values.yaml')['image']['digest'] == 'sha256:'+'a'*64
        assert load(local/'helm/environments/preprod'/f'{s}-values.yaml')['image']['digest'] == 'sha256:'+'b'*64
    assert load(local/'helm/environments/prod/release-record.yaml')['release'] == '9.0.0'

if shutil.which('helm'):
    for e in envs:
        for s in services:
            subprocess.run(['helm','template',s,str(gitops/'helm/charts'/s),
                            '--namespace','taskflow-'+e,'-f',
                            str(gitops/'helm/environments'/e/f'{s}-values.yaml')],
                           check=True,stdout=subprocess.DEVNULL)
    print('PASS: 12 Helm environment renders')
else:
    print('SKIP: Helm CLI not installed; templates not rendered.')
print('PASS: syntax, 16 Argo CD application paths, image references, two local releases, promotion order and rollback.')
