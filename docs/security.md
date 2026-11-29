# Access and operational limits

Passwords use bcrypt and inputs respect its byte limit. The API checks token expiration, account existence, role and complaint scope. Administrator provisioning uses a hidden password prompt or a runtime secret. The CLI refuses to promote an existing citizen implicitly. Production startup rejects demonstration settings and short or known default signing secrets.

The API adds a server-generated request ID, frame restrictions and content-type protection. Auth and upload endpoints have fixed-window limits per connected peer. Demo mode also limits writes, upload size and attachment count. Limits are process-local. Use a shared limiter and a trusted proxy configuration when scaling beyond one worker. Exact origins are configured through `CORS_ORIGINS`.

Private attachments use generated filenames and ownership-checked downloads. Browser logout removes the local bearer token. Existing tokens remain valid until expiry. The project does not implement refresh-token rotation, password recovery, malware scanning or durable object storage. Keep real personal information out of the shared demonstration.

The CI definition includes a redacted Gitleaks scan. Its remote result remains unverified. [Verification](verification.md)
