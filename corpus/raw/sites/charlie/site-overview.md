---
document_id: SITE-CHARLIE-OVERVIEW
title: Site Charlie Overview
document_type: approved_site_configuration
product: null
applicable_versions: []
revision: "1"
effective_date: 2026-10-01
status: current
superseded_by: null
authority_level: 80
site_scope: CHARLIE
---

# Site Charlie Overview

## Role of the Site

Site Charlie is a smaller Orion deployment running an approved, deliberately older software baseline. It has one OCM node for call control, one GX500 media gateway, and a fleet of EP9200 desk endpoints. The site holds an approved waiver, WAIVER-C-012, that keeps it on its current OCM version until a planned hardware refresh in FY2027. Documentation for Site Charlie must match the software versions installed at the site, as recorded in SITE-CHARLIE-SOFTWARE-BASELINE.

## Equipment Summary

| Role | Unit | Notes |
|---|---|---|
| OCM primary | OCM-C-01 | Call control |
| GX500 primary gateway | GX-C-009 | Media gateway |
| Desk endpoints | EP9200 fleet | Managed as a single fleet |

Software levels, network values, and unit serials are recorded in SITE-CHARLIE-SOFTWARE-BASELINE, SITE-CHARLIE-NETWORK-CONFIG, and SITE-CHARLIE-EQUIPMENT-INVENTORY.

## Related Site Documents

- SITE-CHARLIE-EQUIPMENT-INVENTORY: units and serial numbers
- SITE-CHARLIE-NETWORK-CONFIG: voice and management VLANs
- SITE-CHARLIE-SOFTWARE-BASELINE: approved software and firmware versions, plus the waiver note
- SITE-CHARLIE-CHANGE-LOG: approved changes, including the baseline freeze
- SITE-CHARLIE-MAINTENANCE-HISTORY: completed maintenance windows

## Key Contacts

These are role-based contacts for Site Charlie. Names are placeholders held for the fictional exercise.

| Role | Contact |
|---|---|
| Site operations lead | Charlie Operations Desk (charlie-ops@example.invalid) |
| Network administrator | Charlie Network Team (charlie-net@example.invalid) |
| Orion field engineer | Charlie Field Support (charlie-field@example.invalid) |
| Waiver owner | Charlie Change Board (charlie-cab@example.invalid) |

## Change Control

Under WAIVER-C-012 and change request CR-C-040, no software upgrades are made at Site Charlie before the FY2027 hardware refresh. Any proposed deviation from the baseline requires a new change request reviewed against the waiver. Completed maintenance windows are recorded in SITE-CHARLIE-MAINTENANCE-HISTORY.
