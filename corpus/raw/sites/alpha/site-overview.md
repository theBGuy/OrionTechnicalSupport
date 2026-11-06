---
document_id: SITE-ALPHA-OVERVIEW
title: Site Alpha Overview
document_type: approved_site_configuration
product: null
applicable_versions: []
revision: "1"
effective_date: 2026-10-01
status: current
superseded_by: null
authority_level: 80
site_scope: ALPHA
---

# Site Alpha Overview

## Role of the Site

Site Alpha is a clustered Orion deployment that serves as a primary voice location. It runs a two-node OCM pair for call control, a primary and backup GX500 media gateway pair, and a fleet of EP9200 desk endpoints. This document is the approved site-level summary; detailed values are held in the companion Site Alpha documents listed below.

## Equipment Summary

| Role | Unit | Notes |
|---|---|---|
| OCM primary | OCM-A-01 | Call control, primary node |
| OCM secondary | OCM-A-02 | Call control, secondary node |
| GX500 primary gateway | GX-A-017 | Primary media gateway |
| GX500 backup gateway | GX-A-018 | Backup media gateway |
| Desk endpoints | EP9200 fleet | Managed as a single fleet |

Software levels, network values, and PSU revision state for each unit are recorded in SITE-ALPHA-SOFTWARE-BASELINE, SITE-ALPHA-NETWORK-CONFIG, and SITE-ALPHA-EQUIPMENT-INVENTORY.

## Related Site Documents

- SITE-ALPHA-EQUIPMENT-INVENTORY: units, serial numbers, and PSU revision state
- SITE-ALPHA-NETWORK-CONFIG: VLANs and subnets
- SITE-ALPHA-SOFTWARE-BASELINE: approved software and firmware versions
- SITE-ALPHA-CHANGE-LOG: approved changes, including one approved change that is still pending
- SITE-ALPHA-MAINTENANCE-HISTORY: completed maintenance windows

## Key Contacts

These are role-based contacts for Site Alpha. Names are placeholders held for the fictional exercise.

| Role | Contact |
|---|---|
| Site operations lead | Alpha Operations Desk (alpha-ops@example.invalid) |
| Network administrator | Alpha Network Team (alpha-net@example.invalid) |
| Orion field engineer | Alpha Field Support (alpha-field@example.invalid) |
| Change coordinator | Alpha Change Board (alpha-cab@example.invalid) |

## Change Control

All changes at Site Alpha pass through the site change board and are recorded in SITE-ALPHA-CHANGE-LOG with a change request ID. Maintenance windows are used for any change that touches call control or gateway hardware. Completed windows are logged in SITE-ALPHA-MAINTENANCE-HISTORY.
