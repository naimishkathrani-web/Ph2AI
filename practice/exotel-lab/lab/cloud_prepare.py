"""Build only the isolated transport service; never upload local credentials."""
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CLI = str(Path(os.environ['LOCALAPPDATA']) / 'Google/Cloud SDK/google-cloud-sdk/bin/gcloud.cmd')
PROJECT = 'motabhai-514305'
REGION = 'asia-south1'
IMAGE = f'{REGION}-docker.pkg.dev/{PROJECT}/motabhai-lab/transport:v16'


def run(*args):
    result = subprocess.run([CLI, *args, f'--project={PROJECT}', '--quiet'],
                            capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


def main():
    repos = json.loads(run('artifacts', 'repositories', 'list', f'--location={REGION}', '--format=json'))
    if not any(item['name'].endswith('/motabhai-lab') for item in repos):
        run('artifacts', 'repositories', 'create', 'motabhai-lab', '--repository-format=docker', f'--location={REGION}')
    stage = ROOT / '.lab-private' / 'build-source'
    stage.mkdir(parents=True, exist_ok=True)
    for relative in ('requirements.txt', 'app/__init__.py', 'app/audio.py',
                     'lab/__init__.py', 'lab/bridge.py', 'lab/mumbai_hybrid.py',
                     'lab/server.py', 'lab/Dockerfile'):
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    config = stage / 'cloudbuild.json'
    config.write_text(json.dumps({'steps': [{'name': 'gcr.io/cloud-builders/docker',
        'args': ['build', '-f', 'lab/Dockerfile', '-t', IMAGE, '.']}], 'images': [IMAGE]}))
    result = json.loads(run('builds', 'submit', str(stage), f'--config={config}',
                           f'--region={REGION}', '--async', '--format=json'))
    print(json.dumps({'build_id': result['id'], 'region': REGION, 'image': IMAGE}), flush=True)


if __name__ == '__main__':
    main()
