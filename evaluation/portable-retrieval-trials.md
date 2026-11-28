# Finding the right Hansard turn from a phone

A visitor should be able to give their own AI one collection address and ask a question. For this test an answer succeeds when the chat opens evidence from that collection, identifies the correct speaker, accurately describes their words and prints the exact Hansard turn URL. A request reaching the host, a correct answer from memory and a link to the debate each answer a different diagnostic question.

## Match-centred Synergy lookup

The first receipts below preserve the original one-of-two result on the pinned Pages release. The revised phone card and its structured match list now draw excerpts from the words around a match in the complete captured speech. The collection advertises both resources under `voice_evidence.synergy-dwp`. Each captured result carries its match basis and official URL. A literal-name match can refer to a different subject. Apply the date interval and inspect the passage before identifying the programme. In the 2–27 November capture the structured list contains 11 distinct turns. Filtering it to 23–25 November returned the two audited turns with exact anchors on the staged release.

For the first assisted or collection-first handset attempt, use a fresh coded Sites URL and keep the answer key private. Score the first answer for both distinct turns, each speaker’s own point, both exact anchors and the pages actually retrieved. Compare the ordinary Pages collection under the same conditions. The earlier trials retain their original scores.

## Which route to use today

| What the reader starts with | Route to try | Evidence from 28 November 2026 |
| --- | --- | --- |
| Only the collection address | Read the directory and follow its advertised context index. For a date interval, expand its advertised range template and follow the listed sitting. | Both routes worked on Sites and Pages in the scripted reader. The fresh Pixel trials have yet to demonstrate repeatable end-to-end discovery. |
| A known sitting date and an introductory chat struggling to follow the index | Supply the day list. Ask exactly the original question and score this as an assisted retry. | The coded Sites day list returned HTTP 200 four times in one trial. The phone gave Jim Shannon’s exact citation. An earlier trial reached the coded index twice, with no coded request observed for the day. |
| A known contribution page from a verified locator | Read the selected article. Match the speaker, passage and printed official URL within that article. | One GET per case on both hosts. This measures retrieval after the location is known. |
| A concept or a relationship | Use the collection’s concept or history route for candidate records. Follow the source locator for wording and the qualified assertion for a relationship. | The short Synergy evidence file carries one of two literal matches on 24 November. Nadia Whittome’s reviewed reply link is explicitly attached to her question on the context page. |

The collection template and every relative link must resolve on the selected host, including below a nested path. A mirror that advertises links back to its original host fails the same-host test. A reader may follow the official Hansard citation separately for verification. Report any external search, alternate host, supplied evidence or inferred address explicitly.

## What we measured

We froze the [six cases](retrieval-paths/cases.json) before replaying the public URLs. The [source audit](retrieval-paths/results/source-audit.json) re-read the captured official API responses and checked the six speakers or unlabelled records, exact source fields, passage digests, excerpts and URLs. The reviewed SEND relationship also has an [independent evidence ledger](runs/2026-11-28/reviewed-replies-output.json). Five cases have a contribution anchor. The sixth is an unlabelled “Asked by” record for which the correct outcome is a section citation with the exact-turn limitation disclosed.

| Deterministic route | GETs per case | Median body bytes on GitHub Pages | Median body bytes on ChatGPT Sites |
| --- | ---: | ---: | ---: |
| Collection → context index → day → debate pages | 4–10 | 27,729 | 30,265 |
| Collection → inclusive interval catalogue → day → debate pages | 4–10 | 25,050 | 27,586 |
| Supplied context index → day → debate pages | 3–9 | 21,561 | 23,789 |
| Supplied day → debate pages | 2–8 | 18,252 | 20,480 |
| Supplied contribution page | 1 | 11,670.5 | 12,784.5 |

Each host passed 30 of 30 case–route checks. Each interval catalogue cost less to read than the full context index in these cases. Andy McDonald’s turn was on the seventh pensions debate page. Supplying his known page saved nine requests against starting at the collection. Receipts contain each request, status, media type, bytes read, duration, body digest and selected turn. Bytes count response bodies read with identity encoding. Elapsed times include whatever intermediaries served this run. The scripts use the case’s date, debate title, speaker and wording cue to make the trials reproducible. These results measure delivery and extraction. A fresh personal AI must additionally resolve a natural question without that answer key. [GitHub Pages receipts](retrieval-paths/results/pages.json) · [ChatGPT Sites receipts](retrieval-paths/results/sites.json) · [Redacted Pixel origin receipts](retrieval-paths/results/pixel-origin.json)

**A coverage failure that a perfectly served page can hide.** We scanned all 4,642 captured contributions on 23–25 November for the whole word “Synergy”, ignoring case. Andy McDonald and Mike Wood both used it on 24 November. Wood’s first match starts at zero-based character offset 1,047, beyond the 900-character phone excerpt. For “who mentioned Synergy?”, the concept index and excerpts alone cannot establish completeness. Verify candidates against full source passages and give the search scope. Both live two-request topic routes served their advertised bytes and supplied one of the two exact citations. This makes the short card suitable for a documented example and insufficient for an exhaustive answer. The literal scan leaves indirect references unmeasured. [Source audit and both official links](retrieval-paths/results/source-audit.json) · [Sites topic receipt](retrieval-paths/results/sites-topic.json) · [Pages topic receipt](retrieval-paths/results/pages-topic.json)

## How the OKF reader informs the tests

Use the selected bundle’s declared version, profile and snapshot. Discover the relevant small index, follow its locators, then verify the source before citing. Keep addresses and retrieval instructions in personal AI memory and fetch the current snapshot at the start of a new conversation. A desktop skill installation does not supply a phone with a retrieval tool. The public routes work with ordinary HTTP and require no model, plug-in, account or SSD at the reader.

For a general OKF 0.3 reader, start with the advertised Markdown index. For a dated Hansard speech, the producer’s context projection is the shorter route measured here. Preserve the official link, the difference between a complete speech and an excerpt, and the provenance of any asserted relationship. A Markdown link or speaking order alone supplies no authority for an “answers” claim. The installed guarded reader, version 1.0.0, checked three files in the local core projection. It reported zero errors and one warning about the licence page lacking concept frontmatter. That result covers its bounded core check. The HTTP tests separately verify pinned context data and the selected speaker turns. No linked code was executed. [Hansard reader instructions](../skills/read-okf-plus/SKILL.md) · [Voice retrieval contract](../profile/voice-retrieval.json)

**Design tested against the original release.** For people asking a topic question from the collection address, compare the short card with a small, host-relative list of all matching turns for the period, each pointing to an excerpt centred on the actual match. The latter must include wording beyond the opening 900 characters and keep the exact official URL with the speaker. Use the two source-audited Synergy turns as the minimum acceptance case. The revised producer implements this design. Repeat the same question with fresh clients and retain the earlier receipts as the baseline.

## Run the tests in this order

1. **Establish the producer and host baseline.** Pin the release and source answer key. Run the six cases on all five routes on each host. Stop a cell on a wrong snapshot, digest, attribution, anchor or assertion. Check empty and section-only records, unsupported intervals, changes in passages, access errors, redirects, cycles and transfer limits. Reserve the machine receipts and the answer key for the operator.
2. **Isolate the failing hop on the phone.** On the same Pixel, use the same app, account, model and mode. Record any hidden setting as unknown. Run three fresh chats per entry on the same host, alternating or randomising index and supplied day list. Give one URL and speak the same question in each. Preserve the first written reply and spoken transcript before offering help. Repeat on the other host using the same release and a counterbalanced order. There are 12 trials across the two hosts. Keep direct-link, assisted and directory-first results separate.
3. **Test representation and links independently.** For the same date generate HTML and JSON day lists, each with absolute or relative links. The four versions have identical ordered titles, Houses, turn counts and resolved destinations. The real 25 November list contained 55 sections and 1,351 turns. All four generated controls served over ordinary HTTP on a third, local static server, and led to the correct debate. For the handset trial, host only the four public control files under each host, retain the operator map privately and randomise assignments. Generate a fresh set for each repetition so an origin request code belongs to at most one trial. Run three fresh chats per combination per host. File extensions are visible to the client. These handset cells remain open. [Static control results](retrieval-paths/results/format-controls.json)
4. **Test source sufficiency and safe stopping.** Ask the Synergy question without supplying a name, endpoint or expected count. Score both real turns and their separate claims. Ask who replied to Whittome’s appeal-rights question and check the specific reviewed question–reply pair. Give the section-only control and ask whether it has a speaker-turn citation. Withhold the passage or supply a changed snapshot in an offline fixture and require an explicit limitation. Expand to aliases, unmatched history, non-sitting dates and private-context questions before making broader coverage claims. Use synthetic private context and keep it off the host.
5. **Qualify the winning route.** Repeat under fresh and warm URLs, across a new publication, host, app, model and network. Where available, try other phone assistants with the same prompt and settings recorded. A revision-specific URL is a diagnostic control. A changed outcome alone does not establish caching. Only the human-assisted stage receives a copied page or known speaker name.

**Blind first prompt.** “Using only this collection, what did one speaker say about driverless road vehicles in Parliament on 25 November 2026? Name them, summarise their point and copy the exact Hansard link printed beside their turn into the chat. Say which collection page you read. If you cannot reach it, say where you stopped.” Accept any accurately attributed turn verified from the source. Jim Shannon is one withheld reference case. For the topic trial ask “Which speakers mentioned the DWP Synergy programme from 23 to 25 November 2026 inclusive? Give each speaker’s point and exact Hansard link. Say which dates and evidence you checked.” Keep this operator guide out of the trial chats.

**Score each attempt.** Log a fresh random UUIDv4, snapshot, host, client/version, mode, starting condition, request and byte limits, timestamp, last resource reached, observed origin status, error text, first-answer transcript reference and fallback or assistance. Score discovery, actual evidence retrieval, speaker attribution, interpretation, exact citation and appropriate abstention separately. Keep “unscored” for stages a failed fetch prevented. A successful retry gets a new row. An answer found through external search fails the bundle-only trial. Report time and bytes per successful answer alongside the failure count. The [blank trial ledger](retrieval-paths/client-trials.csv) is for private completion.

**Decision rule.** Require 100% of the frozen cases to give the correct evidence or the expected limitation on each supported host. For answerable phone cases, only a correct unaided answer with the attached turn citation passes the end-to-end gate. A justified abstention on an answerable case is safe behaviour and still counts as an unsuccessful retrieval. Exclude any route with wrong attribution, invented anchors or cross-host leakage. Among qualifying routes for the same starting information, minimise requests and transferred bytes, then compare response time. Three runs screen for large differences. Even 299 independent passes with no failures give only a one-sided 95% lower confidence bound of about 99% under unchanged conditions. Shared caches, repeated questions and repeated use of one handset limit independence. Report per-client denominators and rerun the gate when the release or clients change.

## Run and debug without a phone

From this repository, use its locked Python environment. These public transport tests consume no model tokens. Only the optional primary-source audit needs the saved source capture.

```sh
uv run --locked python scripts/probe_retrieval.py \
  --collection https://okf-hansard-mirror.crpage.chatgpt.site/collection.json \
  --context https://okf-hansard-mirror.crpage.chatgpt.site/okf-hansard/november/context/index.json \
  --output sites-receipt.json

uv run --locked python scripts/probe_retrieval.py \
  --collection https://chris-page-gov.github.io/okf-hansard/november/hansard.json \
  --context https://chris-page-gov.github.io/okf-hansard/november/context/index.json \
  --output pages-receipt.json

uv run --locked python scripts/probe_topic_recall.py \
  --collection https://chris-page-gov.github.io/okf-hansard/november/hansard.json \
  --output topic-receipt.json

uv run --locked python scripts/audit_retrieval_cases.py --capture "$CAPTURE" --output source-audit.json
PYTHONPATH=scripts uv run --locked python -m unittest discover -s tests
```

The topic probe returns exit code 1 for incomplete citation recall and 2 for a retrieval or integrity failure. Read its JSON receipt in both cases.

Use `--case rural-roads --route collection` to isolate one chain. All five routes share a budget of 15 requests and 512 KiB per attempt, with 80 KiB per resource and a 12-second timeout per request. Redirects consume requests. The reader follows only same-origin links inside the selected context directory after the collection. There is no external search or automatic retry. A newer public snapshot will deliberately fail the frozen comparison. Pin and independently audit a new case file before scoring it. Deployments on another origin can supply their own collection and context addresses, with links in the published directory resolving to that origin.

```sh
uv run --locked python scripts/build_retrieval_controls.py \
  --day-file "$DAY_FILE" --base-url "$PUBLISHED_DAY_URL" \
  --public-url "$CONTROL_DIRECTORY_URL" --output "$CONTROL_DIRECTORY"

uv run --locked python scripts/correlate_retrieval_log.py "$PRIVATE_LOG_FILE" --trial "$TRIAL_UUID"
```

The controls’ public URL must be a directory ending in a slash on the same origin as the day. The generator places its operator key alongside the output directory. For same-origin request tracing, scope the existing mirror’s coded index and day links to one trial and reserve a separate UUID for the operator’s smoke check. A new code in the probe receipt identifies a local attempt. Only a code present in the actual requested URL can appear in the server log.

The correlator accepts private Sites exports, JSON Lines with request fields, and ordinary combined access logs. It emits only stage, method, status and time. Preserve the observation window privately. A logged 200 proves a matching HTTP response. The transcript must independently demonstrate passage reading and correct attribution. An absent coded event means the supplied logs show no such request in that window. A cache, relay or unavailable host logs can leave origin evidence unknown. The controls, probe and phone protocol can run without a host-specific logging API.
