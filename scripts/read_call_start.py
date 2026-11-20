import subprocess
import json

cmd = [
    "gcloud.cmd", "logging", "read",
    'resource.type="cloud_run_revision" AND resource.labels.service_name="ph2ai-mvp" AND timestamp>="2026-11-20T16:16:00Z" AND timestamp<="2026-11-20T16:18:15Z"',
    "--project=motabhai-514305",
    "--limit=100",
    "--format=json"
]
res = subprocess.run(cmd, capture_output=True, text=True)
data = json.loads(res.stdout or "[]")
print(f"Total entries: {len(data)}")
for entry in reversed(data):
    ts = entry.get("timestamp")
    text = entry.get("textPayload")
    json_p = entry.get("jsonPayload")
    msg = text or (json.dumps(json_p) if json_p else "")
    print(f"[{ts}] {msg}")
