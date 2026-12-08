# Security and privacy

Public registration creates a citizen. Staff and administrator provisioning uses a trusted CLI and an exact department or role. Passwords use bcrypt with its 72-byte input bound. The API signs expiring HS256 bearer tokens with a private key. Logout persists a token digest. Password reset increments the account session version. Disabled users lose access on the next authenticated request.

Private queries enforce citizen ownership, departmental scope and the verification-account boundary. Officers can claim available cases. Supervisors control reassignment. Staff-only comments stay out of the public timeline. Evidence withdrawal is restricted to the uploader or an administrator with case access. There is no case-deletion API.

Production requires PostgreSQL, exact HTTPS origins and durable storage on Vercel or Render. It rejects demo flags and demo-seeded databases. The runtime role has no schema creation, complaint deletion or user-role update privilege. PostgreSQL stores keyed rate windows across function instances. Fixed windows use the connected peer, so people behind one proxy can share a limit. Logs emit request identifiers, methods and result codes. Validation errors omit input values.

New evidence receives a generated storage key and SHA-256 digest. File type, extension, bounded stream length and supported content structure are checked before persistence. Downloads check complaint access and integrity and force attachment disposition. The hosted upload limit is 4 MiB. The legacy inventory command records a first observation for existing bytes. Full malware scanning and content disarm are outside the current upload pipeline.

Public analytics expose service-wide totals. Breakdowns and map cells require five distinct citizens. The public API excludes account identifiers, precise coordinates, addresses, officer notes and attachments. Verification cases are excluded even after their accounts are retired.

The portal stores its bearer token in browser local storage. This makes script execution within the portal origin a session risk. Next.js emits frame, content-type, referrer and permissions headers and restricts embedded objects, framing and form destinations. Authentication uses an explicit authorization header. Email action tokens travel in URL fragments and are consumed once. Provider acceptance records a receipt. Mailbox delivery requires separate provider evidence.

CI runs redacted Gitleaks, pip-audit and npm audits. The release tests include access-policy assertions for separate citizens, departments and evidence owners. Capacity under a sustained production load and independent penetration testing have not been measured.

[Verification](verification.md) · [Database privileges](database.md) · [Deployment](../DEPLOY_STEPS.md)
