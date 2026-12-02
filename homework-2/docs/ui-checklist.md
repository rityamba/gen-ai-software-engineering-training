# UI checklist

Manual checks of the web interface (product plan, Phase 4). jsdom does not compute a layout, so these run in a browser.

**Prepare:** `npm --prefix frontend ci && npm --prefix frontend run build`, then `uv run uvicorn ticket_system.app:create_app --factory --port 8000`, and open `http://localhost:8000/`. Repeat every row at a width of 375 px and of 1280 px.

**Last run:** 2026-11-30, by Claude Code with a Playwright script in headless Chromium, against the production build.

| # | Flow | Steps | Expected result | 375 px | 1280 px |
|---|---|---|---|---|---|
| 1 | UF-1 | New ticket: subject "Refund asap", description "I want a refund for the last invoice, please.", category and priority not specified, tick "Classify automatically", create | Details show Billing question, High, confidence 65%, reasoning; "Automatic" | Pass | Pass |
| 2 | UF-1 | Edit, set the category to Account access, save | Category Account access; "Manual"; suggestion still Billing question | Pass | Pass |
| 3 | UF-1 | Edit, set the status to In progress, then Resolved, then New | Resolved: "Not yet", then a time, then "Not yet" | Pass | Pass |
| 4 | FR-8.5 | Classify | A notice with category, priority and confidence; "Automatic" again | Pass | Pass |
| 5 | UF-2 | Import a JSON file with 10 records, records 3 and 7 with a bad email | 10 total, 8 successful, 2 failed, records 3 and 7 with their reasons | Pass | Pass |
| 6 | UF-2 | Show all tickets | 8 tickets more than before | Pass | Pass |
| 7 | UF-3 | Import `tests/fixtures/invalid/truncated.xml` | "Nothing was imported" and the reason; no new tickets | Pass | Pass |
| 8 | UF-4 | Create an urgent billing question, import `sample_tickets.csv`, filter by Billing question and Urgent | Only tickets that match both | Pass | Pass |
| 9 | UF-4 | Choose a combination without matches | "No tickets match these filters." and Clear filters | Pass | Pass |
| 10 | UF-5 | Submit a form with the email "bad" and the description "short" | A message at each field; no request is sent; the first invalid field has the focus | Pass | Pass |
| 11 | FR-8.6 | Go offline, submit a valid form from its end, scrolled down | "Cannot reach the server" is visible without scrolling; the typed text is kept | Pass | Pass |
| 12 | FR-8.9 | Delete, then press Escape | The dialog closes, the ticket stays, Delete has the focus | Pass | Pass |
| 13 | FR-8.9 | Delete and confirm | "Ticket deleted.", the ticket is gone | Pass | Pass |
| 14 | D41 | Type in a new ticket, go to Tickets | Asks before discarding | Pass | Pass |
| 15 | FR-8.7 | Every view above, and a ticket with the longest texts without spaces | No horizontal scrolling; a table at 1280 px, cards at 375 px | Pass | Pass |
