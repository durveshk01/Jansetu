# Hosting topology

The production Next.js portal is the Vercel project `jansetu-civic`. The Python API is `jansetu-civic-api`. They use separate HTTPS origins. The API stores complaints and private evidence in an isolated database in the existing Neon project in AWS US East 2. The protected hourly GitHub Actions job drives escalations and optional email retries. [Portal](https://jansetu-civic-six.vercel.app) · [API readiness](https://jansetu-civic-api.vercel.app/ready)

The older `jansetu` and `jansetu-api` projects run the November demonstration and have separate records and credentials. Compose is a local demonstration with disposable fixture accounts. The Render blueprint is an alternative Docker deployment. Its filesystem is ephemeral unless a disk is explicitly mounted. The blueprint selects database evidence storage.

[Setup, configuration and troubleshooting](../DEPLOY_STEPS.md) · [Verification](verification.md)
