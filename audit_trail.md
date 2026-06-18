audit_trail.md
1. What fields would each audit log entry contain, and why?
Each entry should let a regulator reconstruct who did what, to whom, when, why, and from where, and verufy nothing was altered afterwards:

event_id - unique identifier for the log entry.
timestamp - UTC, ISO 8601. Unambiguous, timezone-explicit time is essential during an inspection.
officer_id (and role) - who performed the action; the bassi for accountability
action_type - a categorized action (KYC_APPROVAL, LARGE_TXN_CLEARANCE, COMPLLIANCE_OVERRIDE). Categorising it is what makes the entry queryable
target_id - the customer, transaction, or waller the action applied to.
old_valie -> new-value - what changed. For overrides this is critical: it shows exactly what a human altered.
reason - the justification given. Regulators scrutinize the stated reason for manual overrides more than almost anything else.
outcome - approved/rejected/flagged.
source_itp and session_id - the forensic record of where and how.
prev_hash - links this entry to the previous one



2. Making the trail tamper-evident without a full blockchain

The core technique is hashing chaining: each entry stores a SHA-256 hash of its own concepts plus the previous entry's hash. The entries form a chain, so altering any past record changes its hash and breaks every subsequent link - recomputing the chain reveeals exactly where tampering occured. This is the central blockchain idea (linked hashes) without the distributed consensus or mining.

Three reinforcements sit on top:
Append-only storage - database permissions that allow INSERT but deny UPDATE/DELETE on that audit table.
Digital signatures on each entry (or periodic batches), so authenticity is independently verifiable.
Periodic external anchoring - publishing the latest chain hash to an independent trusted-timestamping service, so a third party can verify the log's state at a point in time.

This makes the trail tamper-evident - tampering is always detectable - rather than claiming to be tamper-proof



3. Query: all compliance overrides by any officer in the last 90 days

SELECT event_id, timestamp, officer_id, action_type, target_id, old_value, new_value, reason
FROM audit_log
WHERE action_type = 'COMPLIANCE_OVERRIDE'
  AND timestamp >= NOW() - INTERVAL '90 days'
ORDER BY timestamp DESC;

Two practical notes to mention: "by any officer" means there's deliberately no officer_id filter - but officer_id is in the SELECT so the SEC sees  who did each one. And an index on (action_type, timestamp) keeps it fast on a large log.

