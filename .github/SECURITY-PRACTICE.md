# ARDA WEB security maintenance

ARDA WEB is a public, informational, static website. Do not commit client files, court-file attachments, credentials, access tokens, personal or privileged material, or confidential drafts. Public verification files are not authentication secrets. Keep sensitive work outside public repositories, including branches, issues and Actions artifacts.

- Run the read-only security gate before publishing. It runs on pull requests, main pushes and weekly; failure must be investigated before merging. It detects selected credential formats, private file types, active insecure resources, external scripts and unsafe JavaScript sinks. It is not a complete secret scanner or a penetration test.
- Use GitHub native secret scanning and push protection on public repositories; review alerts and rotate/revoke exposed credentials immediately, including those deleted from main. Never copy matching secret values into logs.
- Protect both default branches against deletion and force pushes; use reviewed pull requests and required passing checks where compatible with maintainership. Keep 2FA/passkeys, recovery codes offline, and review authorized apps, collaborators and tokens.
- Keep Actions read-only by default and pin actions to verified upstream commit SHAs; do not run untrusted privileged workflows. Check dependency advisories and test updates in an isolated branch.
- Keep HTML, RSS, canonical metadata, sitemap and robots unchanged for internal security changes unless separately tested; never use client-side CSP as a substitute for account protection. Any CSP rollout must test all languages and map/search functions.
- Review account settings, secret alerts, dependency advisories and public website HTTPS headers periodically. Keep an offline, private backup. If compromise is suspected, stop publication, revoke access, preserve evidence, verify trusted commits and restore only after incident review.
