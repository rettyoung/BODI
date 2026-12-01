# Request to FERC Online Support: automated read access to eLibrary and ferc.gov news

**Not sent (1 Dec 2026).** Rett does not expect a request to lift the block, so the tracker now reads FERC
without eLibrary: the Federal Register's Combined Notices of Filings (collector), FERC's news page and meeting
summaries (the Sweep's own reader), eSubscription mail, and the Friday manual pass for document text. The draft
is kept in case that changes.

Draft for Rett to send from his own mailbox (Claude does not send mail). Address: `FERCOnlineSupport@ferc.gov`
(eLibrary and eSubscription help desk; telephone 866-208-3676; check both on ferc.gov before sending). Fill in
the bracketed telephone line, and attach nothing.

---

**Subject:** HTTP 403 on eLibrary search and ferc.gov news for a low-volume regulatory tracker since 12 November 2026

FERC Online Support,

Since 12 November 2026 two public FERC resources have answered our requests with HTTP 403:

- the eLibrary search service, `https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch`
- the news listing, `https://www.ferc.gov/news-events/news`

Both had answered the same client every night from 18 September to 11 November 2026.

What the client is. Blue Owl Digital Infrastructure keeps an internal tracker of electric-utility and RTO
proceedings that bear on large-load interconnection and tariffs. Once a night a single process asks eLibrary for
new issuances and filings in about two dozen electric dockets (EL25-49, the EL26-67 to EL26-72 series, RM26-4,
ER26-3515 and similar) and for the day's filings that mention large loads or co-location, and downloads the
public documents those searches return.

How it behaves.

- It identifies itself in every request: User-Agent `BlueOwl-RegTracker/4.0` followed by my address.
- It reads `robots.txt` on every host and obeys it, including any crawl delay.
- It waits at least three seconds between requests to one host and makes at most a few hundred requests a night.
- It never logs in, never requests non-public or privileged material, and never retries a refusal.

A check on 1 December 2026 with the same client found the refusal is host-wide, not specific to the search
service: every address tried on `www.ferc.gov` and `elibrary.ferc.gov` answered 403, including each host's
`robots.txt` and home page, while `ecollection.ferc.gov` answered normally in the same minute. (Record:
`data/debug/urlprobe_ferc_access.json` in the tracker's repository.)

Requests.

1. Is the 403 a deliberate block of this client or of the address range it runs from (GitHub-hosted runners,
   Microsoft Azure address space)? If it is deliberate, what conduct would FERC accept: a lower rate, fixed
   hours, a different identification, or a registered contact?
2. If automated reading of the search service is not permitted at all, is there a supported route for the same
   public information: a documented API, a bulk or daily index of new accessions, or an RSS feed by docket?
   We already use eSubscription for the watched dockets; it carries no document text and no new-docket notice.
3. If the block is an unintended effect of a rule aimed at heavier traffic, could this client be exempted?

Until this is settled the tracker reads FERC by hand once a week in a browser and does not attempt any other
route.

Rett Young
Blue Owl Digital Infrastructure
[telephone]

---

## Notes for the file

- Sent: [date]. Reply: [date, summary].
- The accepted-degradations register (`config/accepted_degradations.yaml`) carries the FERC refusal as accepted
  until 2026-12-28; if FERC has not answered by then, the weekly status returns to red and the entry needs a
  decision.
- The six state-commission letters (VA, NC, SC, IL, OH, WV) are separate: `SOURCES.md` open items.
