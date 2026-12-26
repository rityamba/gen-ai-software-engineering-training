# Seed data for the Notion "Bugs" database

Project: this repository (`gen-ai-software-engineering-training`), homeworks 1, 2 and 4.

Every row below comes from the repository history. Severity was assigned while compiling this list; the original reports mostly did not record it.

## Database properties

| Property | Type | Values |
|---|---|---|
| Title | title | |
| ID | text | `BUG-nn` or `TASK-nn` |
| Type | select | Bug, Feature |
| Severity | select | Critical, High, Medium, Low (empty for features) |
| Status | select | Fixed, Open, Done |
| Component | select | HW1 Banking API, HW2 Ticket System, HW4 Notes API |
| Reported date | date | date of the commit or note that recorded it |
| Source | text | commit hash or file |

## Rows

| ID | Title | Type | Severity | Status | Component | Reported date | Source |
|---|---|---|---|---|---|---|---|
| BUG-01 | Unsupported charset or Content-Encoding returns 500 instead of 415/400 | Bug | Medium | Fixed | HW1 Banking API | 2026-11-21 | e71a921 |
| BUG-02 | Invalid percent-encoding in a URL path returns 500 instead of 400 | Bug | Medium | Fixed | HW1 Banking API | 2026-11-21 | e71a921 |
| BUG-03 | Timestamps before year 0000 break the date format and newest-first order | Bug | Low | Fixed | HW1 Banking API | 2026-11-21 | e71a921 |
| BUG-04 | Quadratic repeated-filter check blocks the event loop on long queries | Bug | High | Fixed | HW2 Ticket System | 2026-11-29 | memory-export.md #153 |
| BUG-05 | Small XML file with a long namespace URI uses hundreds of MB of memory | Bug | Critical | Fixed | HW2 Ticket System | 2026-11-30 | memory-export.md #238 |
| BUG-06 | Import error report grows without limit (65 MB response, 942 MB memory) | Bug | High | Fixed | HW2 Ticket System | 2026-11-30 | memory-export.md #238 |
| BUG-07 | Upload silently keeps one of several files and accepts an empty file name | Bug | Medium | Fixed | HW2 Ticket System | 2026-11-30 | memory-export.md #239 |
| BUG-08 | Web UI rejects email domains with ideographic dots that the server accepts | Bug | Low | Fixed | HW2 Ticket System | 2026-11-30 | memory-export.md #437 |
| BUG-09 | Auto-classification does not treat "defect" as a bug keyword | Bug | Low | Fixed | HW2 Ticket System | 2026-12-01 | 292352b |
| BUG-10 | First page of the notes list skips notes | Bug | Medium | Fixed | HW4 Notes API | 2026-12-20 | context/bugs/001 (seeded for the exercise) |
| BUG-11 | Updating a missing note returns 200 instead of 404 | Bug | Medium | Fixed | HW4 Notes API | 2026-12-20 | context/bugs/001 (seeded for the exercise) |
| BUG-12 | SQL injection in search exposes private notes | Bug | Critical | Fixed | HW4 Notes API | 2026-12-20 | context/bugs/001 (seeded for the exercise) |
| BUG-13 | Updating a note without `is_private` makes a private note public | Bug | High | Open | HW4 Notes API | 2026-12-20 | context/bugs/001/security-report.md, finding 2 |
| TASK-01 | Filter transaction history by account, type, status and date | Feature | | Done | HW1 Banking API | 2026-11-21 | b6b64a0 |
| TASK-02 | Bulk import of tickets from CSV, JSON and XML | Feature | | Done | HW2 Ticket System | 2026-11-30 | 67a17b4 |
| TASK-03 | Web UI for tickets | Feature | | Done | HW2 Ticket System | 2026-11-30 | 530d4d1 |
| TASK-04 | Single-command agent pipeline for bug fixing | Feature | | Done | HW4 Notes API | 2026-12-20 | d8d77bb |
