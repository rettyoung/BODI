# Brief delivery through the OneDrive outbox (since 2026-11-30)

The scheduled Brief can no longer call `outlook_send_mail`: the session's policy plugins
(`cc-plugin-sec-default`, `cc-plugin-privacy`) refuse it. The Brief therefore writes the finished
email as one HTML file to `/GridDocket/briefs/outbox/`, named `<subject>.html`, and a Power Automate
flow owned by Rett sends it. Claude never holds the recipient address.

## One-time setup (Power Automate, about 10 minutes)

1. make.powerautomate.com → Create → Automated cloud flow. Name: "Utility Tracker brief".
2. Trigger: **OneDrive for Business — When a file is created**. Folder: `/GridDocket/briefs/outbox`.
3. Action: **Office 365 Outlook — Send an email (V2)**.
   - To: your own address (typed here, by you).
   - Subject (expression): `replace(triggerOutputs()?['headers']?['x-ms-file-name'], '.html', '')`
   - Body: the trigger's **File content** (expression `triggerBody()`). OneDrive passes .html files as text, so do NOT base64-decode it.
   - Advanced: Importance Normal. The V2 body is HTML by default.
4. Save. Test: copy any brief HTML into the outbox folder; the email arrives within a few minutes.

## Notes
- Filenames are ASCII ("—" and "·" become "-"): the subject expression reads x-ms-file-name, which garbles non-ASCII characters.
- Built 2026-11-30 as "Utility Tracker brief" under rett.young@blueowl.com; first delivery succeeded 11:03 PT.
- The trigger fires only for files created after the flow exists.
- If the flow's connection expires, Power Automate emails a failure notice; the brief is still in the outbox.
- The brief record carries `"email": {"delivered_to_outbox": true, "file": ..., "subject": ...}`.

## Three additions worth making (proposed 2026-11-30; each is a few minutes in Power Automate)

1. **Move the sent file.** After "Send an email (V2)" add **OneDrive for Business — Move or rename a file**: source =
   the trigger's file, destination `/GridDocket/briefs/outbox_sent/`. The outbox then holds only what has not gone
   out, and a file still sitting there is a failed send. (On 30 Nov the delivered file stayed in the outbox and a
   failure notice arrived 36 minutes later with nothing to say which file it was about.)
2. **A dead-man check for the brief.** A second flow: trigger **Recurrence**, weekly, Monday 11:00 Pacific; action
   **OneDrive for Business — List files in folder** on `/GridDocket/briefs/outbox_sent/` (or `/outbox/` if step 1 is
   not in place); condition: no file whose Created time is today; if true, **Send an email (V2)** to yourself, subject
   `[No brief] Utility Tracker did not deliver today`. Briefs were missing on 19 Oct, 26 Oct, 16 Nov and 23 Nov and
   nothing outside Claude noticed.
3. **The same for the Sweep.** Recurrence Monday 06:00 Pacific; list `/GridDocket/runs/`; no file created today →
   `[No sweep] Utility Tracker Sweep wrote no run record`.

Optional: from 2026-11-30 the Brief also uploads the workbook and the narrative PDF to `/GridDocket/briefs/files/`
(`Utility_Tracker_MASTER.xlsx`, `Utility_Tracker_Weekly_<date>.pdf`). To send them as attachments, add two **Get file
content using path** actions for those names before the send and list them under the email's Attachments; readers
without a Claude sign-in then get both files.
