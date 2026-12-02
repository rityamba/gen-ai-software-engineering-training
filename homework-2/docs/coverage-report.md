# Coverage report

| Part | Tests | Lines | Branches | Gate |
|---|---|---|---|---|
| Backend (`src/ticket_system`) | 525 | 100% | 100% | 86%, branches included |
| UI (`frontend/src`) | 131 | 100% | 97.5% | 86% of lines |

Recorded on 2026-12-01 (backend) and 2026-11-30 (UI) with Python 3.13.13 and pytest-cov, and with Node.js 26.11.1 and Vitest (v8 coverage). The gates fail the test run, so the figures cannot drop unnoticed; this copy is not updated by the tests.

## Backend

`uv run pytest --cov`

```
Name                                       Stmts   Miss Branch BrPart  Cover   Missing
--------------------------------------------------------------------------------------
src/ticket_system/__init__.py                  0      0      0      0   100%
src/ticket_system/app.py                      25      0      2      0   100%
src/ticket_system/config.py                   16      0      2      0   100%
src/ticket_system/details.py                  18      0      4      0   100%
src/ticket_system/errors.py                   49      0      4      0   100%
src/ticket_system/limits.py                   42      0     14      0   100%
src/ticket_system/logs.py                     18      0      2      0   100%
src/ticket_system/models.py                  116      0      4      0   100%
src/ticket_system/openapi.py                  14      0      6      0   100%
src/ticket_system/parsers/__init__.py          0      0      0      0   100%
src/ticket_system/parsers/base.py             35      0      8      0   100%
src/ticket_system/parsers/csv_parser.py       55      0     20      0   100%
src/ticket_system/parsers/json_parser.py      19      0      2      0   100%
src/ticket_system/parsers/xml_parser.py      125      0     56      0   100%
src/ticket_system/routes/__init__.py           0      0      0      0   100%
src/ticket_system/routes/health.py             5      0      0      0   100%
src/ticket_system/routes/imports.py           36      0      4      0   100%
src/ticket_system/routes/query.py             19      0      2      0   100%
src/ticket_system/routes/tickets.py           42      0      2      0   100%
src/ticket_system/routes/ui.py                22      0      2      0   100%
src/ticket_system/services/__init__.py         0      0      0      0   100%
src/ticket_system/services/classifier.py      43      0      6      0   100%
src/ticket_system/services/decisions.py        8      0      2      0   100%
src/ticket_system/services/importer.py        60      0     14      0   100%
src/ticket_system/services/keywords.py         5      0      0      0   100%
src/ticket_system/services/tickets.py         75      0     14      0   100%
src/ticket_system/store.py                    34      0      0      0   100%
--------------------------------------------------------------------------------------
TOTAL                                        881      0    170      0   100%
Required test coverage of 86.0% reached. Total coverage: 100.00%
525 passed, 1 warning
```

## UI

`npm --prefix frontend test`; `main.jsx` (mounting) and the tests themselves are not counted.

```
-------------------|---------|----------|---------|---------|-------------------
File               | % Stmts | % Branch | % Funcs | % Lines | Uncovered Line #s
-------------------|---------|----------|---------|---------|-------------------
All files          |   99.74 |     97.5 |     100 |     100 |
 src/api           |   97.91 |    96.42 |     100 |     100 |
  client.js        |   97.91 |    96.42 |     100 |     100 | 35
 src/components    |     100 |    96.17 |     100 |     100 |
  ImportPanel.jsx  |     100 |    89.28 |     100 |     100 | 24,49,56
  TicketForm.jsx   |     100 |    94.11 |     100 |     100 | 89,92-93
-------------------|---------|----------|---------|---------|-------------------

=============================== Coverage summary ===============================
Statements   : 99.74% ( 398/399 )
Branches     : 97.5% ( 274/281 )
Functions    : 100% ( 135/135 )
Lines        : 100% ( 328/328 )
================================================================================
```

The branches that are not covered, in `client.js`, `ImportPanel.jsx` and `TicketForm.jsx`, are fallbacks and answers that arrive after the view was left.
