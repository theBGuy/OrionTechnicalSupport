---
document_id: SITE-BRAVO-OVERVIEW
title: Site Bravo Overview
document_type: approved_site_configuration
product: null
applicable_versions: []
revision: "1"
effective_date: 2026-10-01
status: current
superseded_by: null
authority_level: 80
site_scope: BRAVO
---

# Site Bravo Overview

## Role of the Site

Site Bravo is a compact Orion deployment serving a single office location. It runs one OCM node for call control, one GX500 media gateway, and a fleet of EP9200 desk endpoints. This document is the approved site-level summary; detailed values are held in the companion Site Bravo documents listed below.

## Equipment Summary

| Role | Unit | Notes |
|---|---|---|
| OCM primary | OCM-B-01 | Call control |
| GX500 primary gateway | GX-B-044 | Media gateway |
| Desk endpoints | EP9200 fleet | Managed as a single fleet |

Software levels, network values, and unit serials are recorded in SITE-BRAVO-SOFTWARE-BASELINE, SITE-BRAVO-NETWORK-CONFIG, and SITE-BRAVO-EQUIPMENT-INVENTORY.

## Related Site Documents

- SITE-BRAVO-EQUIPMENT-INVENTORY: units, serial numbers, and PSU revision state
- SITE-BRAVO-NETWORK-CONFIG: VLANs and endpoint subnet
- SITE-BRAVO-SOFTWARE-BASELINE: approved software and firmware versions
- SITE-BRAVO-CHANGE-LOG: approved and completed changes
- SITE-BRAVO-MAINTENANCE-HISTORY: completed maintenance windows

## Key Contacts

These are role-based contacts for Site Bravo. Names are placeholders held for the fictional exercise.

| Role | Contact |
|---|---|
| Site operations lead | Bravo Operations Desk (bravo-ops@example.invalid) |
| Network administrator | Bravo Network Team (bravo-net@example.invalid) |
| Orion field engineer | Bravo Field Support (bravo-field@example.invalid) |
| Change coordinator | Bravo Change Board (bravo-cab@example.invalid) |

## Change Control

All changes at Site Bravo are recorded in SITE-BRAVO-CHANGE-LOG with a change request ID. Work that touches call control or the endpoint fleet is carried out in a scheduled window and logged in SITE-BRAVO-MAINTENANCE-HISTORY.
