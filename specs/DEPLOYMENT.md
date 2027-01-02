# Deployment Plan

Initial sizing hypothesis from the planning discussion is one Ubuntu LTS VPS with 4 vCPU, 8 GB RAM and 80–100 GB SSD. Validate against the large-book and concurrent-load fixtures. Hosting cost and capacity are unverified.

## Compose Topology

Expose only Caddy through Cloudflare over HTTPS. Route /api to FastAPI with streaming responses and appropriate idle timeouts for SSE. Route the rest to Next.js. Keep Redis, RQ workers, optional AI service and cleanup scheduler private. Separate standard and heavy queues. Keep disabled services out of the default deployment.

Configure public origin, trusted proxy settings, private Redis address, scratch volume, session and ticket secrets, Turnstile keys, retention, upload and expansion bounds, queue capacity, process budgets, repair cap and feature flags. Configure provider credentials and usage caps only in the AI service. Keep secrets outside source and client bundles. Align ingress limits with [admission rules](SECURITY.md), allowing multipart overhead.

## Rollout and Recovery

1. Pin images and tool versions. Validate configuration and required limits. Start private storage, Redis, workers and cleanup before enabling admission.
2. Check API liveness separately from readiness. Readiness requires writable storage with headroom, Redis, active workers, Java and a successful EPUBCheck smoke test. Probe optional workers separately and hide unavailable routes.
3. In staging, run [acceptance tests](TESTING.md) through the proxy, including real downloads, reconnect, deletion and cleanup after interruption. Confirm limits under load before public rollout.
4. Track queue age, active leases, stage failures, validation failures, worker memory, remaining disk, AI spend and overdue deletions. Stop admission when safe capacity is exhausted. Alert on cleanup failure.
5. For upgrades drain active work or maintain compatible readers for existing job revisions. Roll back to the last tested image set on regression. Disable a failing optional route independently. Reconcile outstanding jobs and sweep orphan directories before resuming traffic.

This is a target topology. No server, production credentials or deployed services are assumed.

## Public Launch Gate

The [security page](../apps/web/app/security/page.tsx) and [privacy policy](../apps/web/app/privacy/page.tsx) describe the service as it must run in public. By owner decision on 2026-12-28 these are launch requirements, not verified facts. Test each one at both Hetzner locations, Falkenstein and Ashburn, before the pages go public, or remove the claim.

- Every conversion, including DOC and PDF, runs isolated without network access. The [Linux production profile](#linux-production-profile) does this for every format but has not run on a real server. The Windows staging profile covers DOCX and EPUB.
- Every page uses HTTPS, and HTTP redirects to it. Cloudflare connects to the origin with Full (strict) encryption.
- The owner confirmed the incident response promise on 2026-12-28. Someone monitors privacy@manupub.com for privacy requests and copyright concerns, and security@manupub.com for security reports. Both addresses moved to manupub.com on 2026-12-30. The owner has not yet confirmed that they receive mail there.
- Backups and host snapshots exclude the job directory and Redis.
- Host, proxy and Cloudflare logs omit request details.
- Turnstile and request limits run on the public server.
- The origin accepts traffic from Cloudflare only. Caddy takes the visitor address from CF-Connecting-IP after confirming the peer is Cloudflare. The production profile reads that header. Restricting the origin to Cloudflare is a CloudPanel setting.
- Cloudflare never caches /api. Web Analytics and other script injection stay off, because the page promises no analytics. Check which cookies Cloudflare sets against the page.
- Someone monitors contact@manupub.com, which the [terms](../apps/web/app/terms/page.tsx) name for questions, refunds and copyright complaints. The owner has not yet confirmed that it receives mail.
- The [contact form](../apps/web/app/contact/form.tsx) delivers. Verify manupub.com in Resend with its DNS records, set RESEND_API_KEY in the API process alone and send a test message. Use a key limited to sending. MANUPUB_CONTACT_FROM defaults to form@manupub.com and MANUPUB_CONTACT_TO to contact@manupub.com. Without the key the form is disabled and names the email address.
- The public address is https://manupub.com, as [seo.ts](../apps/web/seo.ts) says. Other addresses, such as www, redirect to it. The public server sends `X-Robots-Tag: noindex` for /samples and /reader.html, as the [staging Caddyfile](../deploy/Caddyfile) does. Cloudflare does not block search crawlers or replace robots.txt.

### Payment Launch Gate

The terms already describe Creem payments and refunds. Check those sections against the finished checkout before charging anyone.

The [draft policy with payments](../apps/web/content/pages/privacy-with-payments.md) describes Manupub with [Creem](https://www.creem.io) as merchant of record. None of this is built. Until it is, keep the draft unpublished. Before its text replaces the current policy

- Keep a finished book for 24 hours and restart that period on payment. The current [retention limits](SECURITY.md#retention-and-observability) delete it on delivery or after 1 minute.
- Make the cookies last as long as the book, and reopen a finished book after the browser restarts.
- Unlock the download only after Creem confirms payment to the server. Allow repeat downloads until deletion.
- Offer Delete File on a finished book. Delete the old book when a new conversion starts. Confirm first when either would delete a paid book.
- Say before payment that the book is available for 24 hours, in this browser only.
- Send Creem no book titles or manuscript text.
- Confirm that Creem accepts custom fixes and marketing services, or name the other payment company in the policy. Delete service files 30 days after the work is finished.
- Update the security page, the deletion times in the FAQ and the retention contract in the same release.

## Linux Production Profile

`MANUPUB_PROFILE=production` runs on one Ubuntu or Debian server behind CloudPanel and Cloudflare, without Docker. The [installer and setup guide](../deploy/README.md) create systemd services for the API, which also serves the exported site, a standard and a heavy worker and cleanup. The API tells browsers and Cloudflare to keep files under `/_next/static/` for a year, because their names change with their content. Pages and other site files are rechecked with `no-cache`. It needs the same settings as staging and takes the visitor address from CF-Connecting-IP, so the web server must accept traffic from Cloudflare only. Each conversion runs in [bubblewrap](../backend/workers/linux.py) without a network, seeing only code, tools and its own job. The worker service limits memory to 2 GB and tasks to 256. A conversion gets 280 processor seconds, set by MANUPUB_CPU_SECONDS, and 512 MB of work files. PDF is offered only while the heavy worker reports in.

Checked on 2027-01-01 in an Ubuntu 24.04 container on Docker Desktop: the installer, readiness, one DOCX, one text PDF and one scanned PDF, and a probe that found no network, settings or other jobs. The Turnstile check was replaced for that run. systemd limits, AppArmor, CloudPanel, Cloudflare and a real server remain unchecked.

## Private Windows Staging

The [Windows exercise](../examples/qualify_staging.py) runs the exported Next.js site behind [Caddy](../deploy/Caddyfile), FastAPI without forwarded-header trust, isolated Redis without persistence, a standard RQ worker and scheduled cleanup. Only loopback is used. The exercise issues an ephemeral certificate and trusts it in the test client. It copies a disposable Python and EPUBCheck runtime and starts each conversion in a separate Windows AppContainer. Follow the [setup](DEVELOPMENT.md#private-windows-staging). Docker is unnecessary for this profile.

The staging API requires MANUPUB_PROFILE=staging, an exact HTTPS MANUPUB_ORIGIN, the private proxy peer in MANUPUB_PROXY and both TURNSTILE_SITE_KEY and TURNSTILE_SECRET. Leave MANUPUB_LOCAL_TOKEN unset and local web admission off. Pass the secret to the API alone. Caddy overwrites X-Manupub-IP from the peer address. The service assumes a trusted host with no untrusted processes able to reach the upstream directly. Never use this loopback trust model behind a public CDN.

Set MANUPUB_REDIS and MANUPUB_STORAGE consistently across processes. The Windows worker requires MANUPUB_RUNTIME prepared by tools/staging_runtime.py. The service supports MANUPUB_MAX_BYTES up to 50000000, MANUPUB_QUEUE_LIMIT default 50 across queues and MANUPUB_MIN_FREE default 536870912 bytes. The [retention limits](SECURITY.md#retention-and-observability) are fixed in code and have no setting. The gateway allows 65536 additional bytes for multipart framing at the maximum file limit. The first cleanup pass caps deadlines left by an earlier version at the current limits without extending them. Keep the private job directory outside backups. Uploads survive a restart only when Redis persists its data (appendonly yes) and MANUPUB_STORAGE is a durable directory. After Redis data loss the cleanup process deletes every stored job. Size the disk for one retained job per visitor and monitor free space.

The private /health/live endpoint checks the API process. /health/ready requires the profile settings, a storage write and free space, Redis, queue headroom, a cleanup heartbeat, no overdue deletion alert and a standard worker heartbeat after a Java EPUBCheck smoke test. Neither endpoint is exposed by Caddy. Stop admission and investigate cleanup_overdue before increasing capacity. A stale heartbeat expires after 12 seconds. The production Linux and Cloudflare topology above remains unqualified.
