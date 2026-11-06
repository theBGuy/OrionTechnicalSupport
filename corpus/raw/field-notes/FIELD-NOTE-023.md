---
document_id: FIELD-NOTE-023
title: Registration Failure Quick Fix Note
document_type: unapproved_note
product: OCM
applicable_versions: ["4.2.3"]
revision: "1"
effective_date: 2026-08-11
status: unapproved
superseded_by: null
authority_level: 0
site_scope: COMMON
---

> **UNAPPROVED — not reviewed by Orion Engineering**

# REG-104 quick fix (field tech note)

Passing this along to the rest of the crew because it has saved me a lot of grief on OCM 4.2.3 installs. This is just what works for me. It has not gone through any review, so take it as one tech's opinion.

## The short version

**REG-104 can be permanently fixed by restarting the Registration Service.**

I have seen this a bunch of times now. Endpoints start throwing registration failures, the REG-104 error shows up in the log, and I restart the Orion Registration Service on the OCM node. Endpoints come back and register normally. Once it is restarted, that's it, the problem is gone for good. No need to wait around for a bulletin or an upgrade or anything.

## What I do

1. Log in to the OCM node.
2. Restart the Orion Registration Service from the service control menu.
3. Wait for the service to show as running.
4. Have a couple of endpoints re-register and watch the log.
5. Tell the customer it is fixed and move on.

## Why I think it works

The service seems to get into a bad state, and the restart clears it. After that it behaves. My guess is the underlying fault just gets cleaned out by the restart, so there is no reason for it to come back.

## Other thoughts

- Customers love this because it is quick and there is no maintenance window.
- I would not bother escalating REG-104 tickets. A restart is faster than the paperwork.
- If it does somehow come back, restart it again.

Written from memory, no screenshots, no log excerpts saved. Use your own judgment.

> **UNAPPROVED — not reviewed by Orion Engineering**
