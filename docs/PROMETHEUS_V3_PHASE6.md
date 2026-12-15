# Phase 6 — Controlled recurring acquisition

Local operator commands:
    python -m super_professeur.prometheus_scheduler add crossref "kinetic energy" --days 1 --rows 10
    python -m super_professeur.prometheus_scheduler enable PLAN_ID
    python -m super_professeur.prometheus_scheduler run-due --allow-network
    python -m super_professeur.prometheus_scheduler history PLAN_ID

Plans begin disabled. Each invocation requires explicit network authorization. List/disable commands are available. No daemon or OS schedule is installed. One due plan per invocation, one active lease per database, eight plan attempts per UTC day, 20 plans, 1–30 day intervals and 20 records per attempt. PubMed can use two requests per attempt; respect provider rules. Only public topics. Five-minute lease expiry prevents stale workers from committing; it is not a hard network timeout. Failures back off to 30 days.

Atomic index, version and journal updates. New means new to the plan, not necessarily newly published. Up to 2,000 tracked identities per plan and 30 retained run reports with old/new metadata and checksums. Not a permanent archive. No pagination, retraction monitoring, automatic scientific verification, teaching promotion or model training. Live API and external scheduling tests remain pending. Tests use simulated acquisitions.
