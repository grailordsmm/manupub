# Go-live plan with PDF

Proposed on 2027-01-01. Steps 1 to 5 are now built as described in the [production profile](DEPLOYMENT.md#linux-production-profile), with the checks listed there. The rest of this page records the state before that. The goal is that manupub.com offers the same conversions as the local app, including PDF, behind public protections. The [public launch gate](DEPLOYMENT.md#public-launch-gate) stays the final check.

## Where the code stands

- Public protections run only with `MANUPUB_PROFILE=staging`, and that profile is tied to Windows ([health check](../backend/workers/health.py), [sandbox](../backend/workers/windows.py)).
- That profile offers DOCX and EPUB only.
- PDF jobs go to the `heavy` queue, and the staging profile refuses to start a heavy worker.
- The [Caddyfile](../deploy/Caddyfile) passes on the address of whoever connects, which behind Cloudflare is Cloudflare.

## Decisions to make first

| Decision | Recommendation |
|---|---|
| How to lock down each conversion on Ubuntu | bubblewrap for no network and a private file view, with systemd limits for memory, processes and CPU time. This replaces the Docker Compose topology in the [deployment plan](DEPLOYMENT.md#compose-topology). |
| PDF CPU limit | Measure long and scanned PDFs on the server before choosing. The current 120 seconds is likely too low, since a 12-page scan used 37. The 300 second wall-clock limit in the [worker](../backend/workers/runner.py) has to fit the choice. |
| Server locations | Launch on one. Jobs, files and Redis live on one machine, so a second location needs visitors kept on the same server. |

## Steps

1. **Public profile for Linux.** Add `MANUPUB_PROFILE=production` with the same bot check, request limits and readiness check as staging. Done when it refuses to start without its required settings.
2. **Linux sandbox.** Run every conversion inside it. Done when a probe shows no network, no access to other jobs, and enforced memory, CPU, process and disk limits.
3. **PDF.** Run a heavy worker with its own readiness signal, and include OCR data and the PDF libraries in the sandbox. Offer PDF only while that worker is ready. Done when reflow, fixed layout and scanned PDFs convert inside the sandbox.
4. **Cloudflare and HTTPS.** Accept traffic from Cloudflare only and take the visitor address from CF-Connecting-IP. Never cache `/api`. Done when two visitors get separate request limits.
5. **Server setup.** Services for the web files, API, both workers, cleanup and Redis, with the job folder and Redis outside backups. Done when the server recovers from a reboot.
6. **Rehearsal.** On a private address on the real server, convert the same files as locally and compare the results. Test downloads, reconnect, deletion, cleanup and several uploads at once.
7. **Launch.** Finish the launch gate and the [open items](ROADMAP.md#open-items), including mail delivery and the made-up reviews. Then open the site to the public.

## Needed from the owner

- Access to the Hetzner server, or running the setup commands yourself.
- Cloudflare settings and Turnstile keys, entered on the server and never in the project.
- A few PDFs you are allowed to test with, kept outside the project.
