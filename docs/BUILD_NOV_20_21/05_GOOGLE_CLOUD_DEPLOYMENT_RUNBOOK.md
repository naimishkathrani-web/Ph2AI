# Google Cloud Deployment Runbook

Version 1.0 | Prepared November 11, 2026 | Revalidate on November 19

This runbook deploys the MotaBhai demo service to Mumbai. It assumes a clean event repository, a verified Google Cloud billing account, and permission to use the prepared design. Treat every value in angle brackets as a placeholder. Do not commit credentials, caller data, recordings, or real test phone numbers.

## Deployment gates

Do not run live model calls until the Google identity review is complete, Vertex AI is enabled for the event project, Gemini 3.5 Flash is available in `asia-south1`, and the project has usable quota. Do not use a global or US endpoint as an automatic fallback. Use mocks while a gate is red.

Do not connect Exotel to a new service until its WebSocket handshake and synthetic audio path pass. Make one short, consented test call, then inspect sanitized metrics before any repeat. SMS and outbound calls each require their own confirmed account route, recipient permission, and tests.

## 1. Select and inspect the project

Use a dedicated event project where possible. In PowerShell:

```powershell
gcloud auth list
gcloud config get-value project
gcloud projects describe <PROJECT_ID>
gcloud billing projects describe <PROJECT_ID>
```

Confirm that the active account and project are the intended ones. Confirm billing is linked and the billing-account identity review is complete in the Cloud Console. A linked billing account or `open` status alone does not prove that verification, model access, or quota is ready.

```powershell
gcloud config set project <PROJECT_ID>
gcloud config set run/region asia-south1
```

Record the project ID in the private event notes, not in a public repository unless the organizer explicitly requires it.

## 2. Enable required APIs

```powershell
gcloud services enable run.googleapis.com `
  cloudbuild.googleapis.com `
  artifactregistry.googleapis.com `
  secretmanager.googleapis.com `
  aiplatform.googleapis.com
```

If Cloud Build cannot access the source or Artifact Registry, fix the specific build identity permissions instead of granting broad project roles.

## 3. Create image repository and runtime identity

```powershell
gcloud artifacts repositories create motabhai `
  --repository-format=docker `
  --location=asia-south1 `
  --description="MotaBhai event demo images"

gcloud iam service-accounts create motabhai-runtime `
  --display-name="MotaBhai Cloud Run runtime"
```

Grant the runtime service account only what the chosen implementation needs. Vertex AI calls generally require `roles/aiplatform.user`; secret access should be granted on individual secrets, not project-wide. Cloud Run's deployer identity and Cloud Build identity are separate from the runtime identity.

```powershell
gcloud projects add-iam-policy-binding <PROJECT_ID> `
  --member="serviceAccount:motabhai-runtime@<PROJECT_ID>.iam.gserviceaccount.com" `
  --role="roles/aiplatform.user"
```

Avoid downloading service-account keys. Use the Cloud Run runtime identity and Application Default Credentials.

## 4. Add credentials to Secret Manager

Create only the secrets required by verified routes. Supply values from a secure local file or approved secret entry method; never put a token directly in shell history, source code, a build argument, or a committed `.env` file.

```powershell
gcloud secrets create exotel-auth-token --replication-policy=user-managed `
  --locations=asia-south1
gcloud secrets versions add exotel-auth-token --data-file=<SECURE_FILE_PATH>
gcloud secrets add-iam-policy-binding exotel-auth-token `
  --member="serviceAccount:motabhai-runtime@<PROJECT_ID>.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"
```

Repeat per credential only after confirming the route is in scope. Restrict local secret files and remove them securely after use. Do not store the bot authentication token in the Exotel WebSocket URL if the account supports a protected authentication header or equivalent mechanism; if a URL token is required, treat it as a credential and rotate it after the event.

## 5. Build and push the image

From the clean repository root, confirm the Docker build context excludes `.env`, credentials, recordings, local model caches, and test audio. The example below uses Cloud Build:

```powershell
$image = "asia-south1-docker.pkg.dev/<PROJECT_ID>/motabhai/motabhai:<GIT_COMMIT>"
gcloud builds submit --tag $image .
```

Use an immutable commit tag for event evidence. Do not deploy `latest` as the only rollback reference.

## 6. Deploy an unrouted revision

Set environment variables only for non-secret configuration. The application must pin its model location to `asia-south1`. Mount secrets using Cloud Run's Secret Manager integration or fetch them at runtime through the runtime identity.

```powershell
gcloud run deploy motabhai `
  --image $image `
  --region asia-south1 `
  --service-account "motabhai-runtime@<PROJECT_ID>.iam.gserviceaccount.com" `
  --cpu 4 `
  --memory 4Gi `
  --concurrency 1 `
  --max 1 `
  --timeout 600 `
  --no-allow-unauthenticated `
  --set-env-vars "GOOGLE_CLOUD_LOCATION=asia-south1,MODEL_ID=<VERIFIED_MODEL_ID>,LOG_CONTENT=false"
```

Confirm the model ID and supported API shape on November 19. Keep `min` instances at zero by default; for a scheduled demo, a single warm instance may reduce startup delay but incurs cost. Increase CPU/memory only after measuring Mithi load and concurrency in the chosen container. The single-instance and concurrency-one settings avoid relying on in-memory call state across instances.

The Exotel callback needs a reachable WebSocket endpoint. Prefer authenticated ingress when Exotel can present supported credentials. If public ingress is necessary, require a high-entropy secret and validate it before accepting media; do not expose an unauthenticated bot stream. Configure Cloud Run ingress and IAM to match the actual supported connection method, then document the chosen control. Do not assume `--allow-unauthenticated` is safe for a call endpoint.

## 7. Verify before connecting a phone number

Check service and revision state, then call the health endpoint:

```powershell
gcloud run services describe motabhai --region asia-south1
gcloud run revisions list --service motabhai --region asia-south1
```

The app should expose a content-free `/health` response that confirms process readiness without exposing secrets or provider details. Verify startup, model-location configuration, audio dependency load, and clean shutdown from logs. Use a local or synthetic WebSocket client to verify handshake, protocol messages, PCM framing, resampling, greeting audio, interruption handling, and close behavior. Confirm logs contain no phone numbers, audio, transcripts, auth headers, or tokens.

Only after these pass, update the Exotel test flow to the deployed WSS URL and configured authentication method. First test with a synthetic caller if supported; otherwise make one short call with a consenting tester. Confirm the greeting and one answer are audible. Capture only sanitized measurements. Do not perform repeated calls after a 429, silence, dropped queue, or one-second disconnect; diagnose first.

## 8. Release, observe, and roll back

Before routing users, record commit, image digest, Cloud Run revision, model ID/location, and test evidence. Add content-free monitoring for request counts, latency, HTTP/provider error class, 429 count, websocket close category, empty model output, audio bytes sent, and queue drops. Do not emit caller content as structured log fields.

If the new revision fails, route traffic back to the last known-good revision:

```powershell
gcloud run services update-traffic motabhai `
  --region asia-south1 `
  --to-revisions=<KNOWN_GOOD_REVISION>=100
```

Then disable or restore the Exotel test flow if necessary. Do not roll back by changing the model to an unapproved region. If billing or quota returns 429, stop live calls and use mocks until the account or quota state changes.

## 9. Shut down after the event

Remove traffic from the demo flow, rotate any URL or API credential exposed to a provider configuration, and scale the service to zero. Preserve only the sanitized evidence the team needs. Delete temporary test data and any unneeded secrets/images according to the event's retention policy. Review billing before deleting the project; project deletion is not a substitute for checking charges or credential rotation.

## Official references

- [Cloud Run WebSockets](https://docs.cloud.google.com/run/docs/triggering/websockets)
- [Cloud Run request timeout](https://docs.cloud.google.com/run/docs/configuring/request-timeout)
- [Cloud Run service identity](https://docs.cloud.google.com/run/docs/securing/service-identity)
- [Secret Manager best practices](https://docs.cloud.google.com/secret-manager/docs/best-practices)
- [Vertex AI IAM](https://docs.cloud.google.com/vertex-ai/docs/general/access-control)
- [Cloud quotas: view and manage](https://docs.cloud.google.com/docs/quotas/view-manage)
- [Cloud quotas: troubleshoot 429 errors](https://docs.cloud.google.com/docs/quotas/troubleshoot)
