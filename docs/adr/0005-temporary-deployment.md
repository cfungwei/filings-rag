---
status: accepted
---

# The AWS deployment is scripted and temporary, not an always-on public site

One command brings the system up on a single AWS instance with Docker Compose and another removes it. It stays up long enough to measure latency and record a demo, and can be brought back when a live link is useful. The project's main result comes from evaluation, which needs no hosting, so an always-on server (about $30 a month) would mostly pay for idle time.

While it is up, access is restricted by IP address or password.

## Considered Options

- **Always-on public site**: shows long-term operation, but costs money every month and needs per-visitor rate limits. The design does not prevent adding it later.
- **Local only**: free, but leaves no cloud deployment to show.
- **ECS with managed Postgres**: more services to list, but more cost and setup for a single-user system.

## Consequences

- Each deployment costs money, expected to be a few dollars. AWS's new-customer credits do not apply, because the owner has had an account before.
- A small CPU instance can run search but will generate slowly. The recorded demo shows the GPU-backed local system, and latency is reported separately for each environment.
- Teardown must remove disks, snapshots and addresses as well as the instance, because those are billed on their own. A budget alert is set before the first deployment.
- There is no scheduled ingest. `ingest` adds only new Filings when run by hand.
