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
