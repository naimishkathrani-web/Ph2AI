"""Deploy the transport lab after its image has built successfully."""
import json
import subprocess
import httpx
from dotenv import dotenv_values
from lab.cloud_prepare import CLI, IMAGE, PROJECT, REGION, ROOT, run

SA = f'motabhaisa@{PROJECT}.iam.gserviceaccount.com'
SERVICE = 'motabhai-exotel-lab'


def main():
    cfg = dotenv_values(ROOT / '.env.lab')
    token = run('auth', 'print-access-token').strip()
    exclusion = {'name': 'motabhai-lab-private-requests', 'description': 'Do not retain authenticated lab endpoint URLs',
        'filter': f'resource.type="cloud_run_revision" AND resource.labels.service_name="{SERVICE}" AND log_id("run.googleapis.com/requests")'}
    endpoint = f'https://logging.googleapis.com/v2/projects/{PROJECT}/exclusions'
    with httpx.Client(headers={'Authorization': f'Bearer {token}'}, timeout=30) as client:
        existing = client.get(endpoint)
        existing.raise_for_status()
        if not any(item['name'] == exclusion['name'] for item in existing.json().get('exclusions', [])):
            created = client.post(endpoint, json=exclusion)
            created.raise_for_status()
    for setting, name in (('LAB_TOKEN', 'motabhai-lab-token'), ('LAB_BRIDGE_ID', 'motabhai-lab-bridge')):
        check = subprocess.run([CLI, 'secrets', 'describe', name, f'--project={PROJECT}'], capture_output=True)
        if check.returncode:
            run('secrets', 'create', name, '--replication-policy=automatic')
        version = subprocess.run([CLI, 'secrets', 'versions', 'add', name, '--data-file=-',
                                  f'--project={PROJECT}', '--quiet'], input=cfg[setting].encode(), capture_output=True)
        if version.returncode:
            raise RuntimeError('Secret version creation failed; no value printed')
        run('secrets', 'add-iam-policy-binding', name, f'--member=serviceAccount:{SA}',
            '--role=roles/secretmanager.secretAccessor', '--condition=None')
    policy = json.loads(run('projects', 'get-iam-policy', PROJECT, '--format=json'))
    for role in ('roles/owner', 'roles/iam.serviceAccountKeyAdmin', 'roles/serviceusage.apiKeysAdmin', 'roles/serviceusage.apiKeysViewer'):
        if any(binding['role'] == role and f'serviceAccount:{SA}' in binding['members'] for binding in policy.get('bindings', [])):
            run('projects', 'remove-iam-policy-binding', PROJECT, f'--member=serviceAccount:{SA}', f'--role={role}', '--condition=None')
    run('run', 'deploy', SERVICE, f'--image={IMAGE}', f'--region={REGION}', f'--service-account={SA}',
        '--allow-unauthenticated', '--min-instances=0', '--max-instances=1', '--concurrency=4',
        '--memory=4Gi', '--cpu=4', '--timeout=600s', '--command=sh',
        '--args=-c,exec uvicorn lab.server:app --host 0.0.0.0 --port 8080 --workers 1 --no-access-log --log-level warning --ws-max-size 150000',
        '--set-env-vars=LAB_MAX_SECONDS=600,LAB_PAIR_TIMEOUT_SECONDS=60,LAB_BOT_MAX_SECONDS=570,GOOGLE_CLOUD_PROJECT=' + PROJECT + ',GOOGLE_CLOUD_LOCATION=asia-south1,GOOGLE_TEXT_MODEL=gemini-3.5-flash,TTS_CPU_THREADS=4,MITHI_MODEL_DIR=/opt/mithi',
        '--set-secrets=LAB_TOKEN=motabhai-lab-token:latest,LAB_BRIDGE_ID=motabhai-lab-bridge:latest')
    url = run('run', 'services', 'describe', SERVICE, f'--region={REGION}', '--format=value(status.url)').strip()
    path = ROOT / '.env.lab'
    lines = path.read_text(encoding='utf-8').splitlines()
    lines = [f'LAB_PUBLIC_BASE_URL={url}' if line.startswith('LAB_PUBLIC_BASE_URL=') else line for line in lines]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'service': SERVICE, 'url': url, 'project': PROJECT}), flush=True)


if __name__ == '__main__':
    main()
