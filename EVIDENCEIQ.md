# EvidenceIQ operations

See [README.md](README.md) for setup, architecture, configuration and testing.

## Local documents

The ADK runner can import a single inline attachment with a display name. Browser attachment behavior depends on the ADK UI. If no filename is supplied, use the bundled demo documents. Uploaded documents remain in session history until the session is deleted. Do not place private data in the bundled demo directory.

## Deployment

Run `bash deploy_cloud.sh` in authenticated Cloud Shell after cloning the project. The script uses the existing project billing account, Secret Manager and a restricted public ADK demo container. It does not create billing accounts. The script needs permission to enable APIs, access project billing, manage the named secret and its IAM binding, act as the runtime service account, build and deploy Cloud Run services, and allow public invocation.

The Cloud Run service uses one instance at most because ADK session storage is in memory. Sessions may be lost on restart. The public demo has no upload support and is intended for fictional data only. For production, add authentication, durable session storage, stronger abuse controls and a reviewed privacy policy.
