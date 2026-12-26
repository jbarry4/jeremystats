# Error report triage: where the last pass left off

The user hands these reports to an agent each day and asks for the bugs to be
patched. This file records what has been read and what was done about it, so
the next pass starts where the last one stopped. Add a section at the top for
your own pass. The Errors view lists only the `.txt` files here, so this file
does not show up in it.

## How to triage

- Since 2026-10-30 a pass runs by itself every morning at 08:47 on
  Bluebarry. The scheduled task "Jarvis daily error triage" runs
  `tools/daily_triage.ps1`, with the prompt in
  `tools/daily_triage_prompt.md`. Its run logs go to
  `%LOCALAPPDATA%\JarvisTriage`. It never commits.

- Each report is `<day>@<machine shard>.txt`, written by `backend/dayreport.py`
  (after 18:00 for today, on the first tick of a new day for yesterday,
  and since `2026.11.30.1` for any day of the week before with records). It
  covers **one computer only**. If a machine never ran Jarvis that day, it has
  no report.
- Read the raw shards as well: `GUI_logs/errors/<day>@<shard>.jsonl`. Older
  named shards (`@Strawbarry`, `@Blackbarry`, ...) come from other machines.
  Each record has `where`, `message`, `detail` (the traceback) and `context`.
- Test faults are left out of the reports by `_is_test_error` in
  `backend/app.py`: the `test: true` flag, `where == "selftest"`, or the
  `/_dev/`, `harness` and `127.0.0.1:879x-8830` patterns. The `test` flag has
  only existed since **2026-10-20 ~15:18**, so harness probes from before then
  (`hb-1`, `hb-other`, `harness-none`, `CSC9000`) look like real faults. They
  are not.
- Before 2026-10-31, a harness run through `tools/harness_run.ps1`, or
  opened against the live app, filed what it provoked inside the app's
  frame as **real**: no `test` flag, and nothing in the message gives it
  away (e.g. "The border hb-other is not on this machine"). Since
  `2026.10.31.1` the runner sets `BARRY_HARNESS_SERVER`, and the frame
  sends `X-Barry-Test`. A fault with no activity lines around it, in the
  minutes a pass was running harnesses, is the usual sign.
- `ui/mode.bounce` is a tripwire, not a crash. Up to 10-23 every one of
  them came from a `web/_dev/*.html` harness calling `_exitView` or `enter`
  directly.
- To find what the person was doing, read the activity lines the report
  prints around a fault. The 10-20 Root Canal bug showed up there, not in
  the traceback.

## Pass 61: 2026-12-26 (morning, scheduled), 12-25 08:50 to 12-26 08:50

Covered: no new fault in the reports. Bluebarry has no 12-23 to 12-25 report and no error shard since 12-18, and nothing listens on 87xx. Its 12-25 activity shard has 18 lines: the 3 and 10 that pass 60 explained, and 5 new `link.scope` lines from 17:20:42Z to 17:23:56Z (12:20 to 12:23 -05:00). Those 5 have no recording open and were written just before the Yule and Hanukkah commit (12:24:25), so they look like page checks. `git fetch` brought nothing: `origin/master` is `03f8e9b9`, which is HEAD. The commits since pass 60 bring no report, shard or other `GUI_logs` file from another machine. The cloud (read only, from `2026-12-21T22:14:06Z` on `updated_at`) had 0 `errors` rows and 0 `activity` rows, and the newest `machines.last_seen` is still 12-21 22:23:38Z. C: has 469 GB free.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-25 | Bluebarry | 0 | No report yet. 18 activity lines, none with a recording open. The weekly email's writer failed (item 1), which the error log does not record |
| 12-22 to 12-26 | cloud (all machines) | 0 `errors` rows | 0 `activity` rows |

1. **Open, needs the user: the lab's Claude key for Hater of AI (Floss) is refused, and has been since 11-20.** Friday's weekly report (`GUI_logs/weekly/20261225-150003-e8aa@...json`) was printed and emailed to the 6 people on the lab list at 15:01:22. Its note was written by Jarvis's plain fallback, because the Claude run ended after 1.9 s with "Failed to authenticate: OAuth token revoked". Every printout from 11-20 to 12-25 (10 of them) carries that error. The last note Hater of AI wrote was 11-13. The report still goes out, so nothing in the error log shows this, and no earlier pass recorded it.
   - Floss tickets take their key from the same place (`backend/floss_key.py`, `here()`), so a ticket run on Bluebarry should fail the same way. This pass did not run one.
   - No code can fix this. Somebody signed in as the lab account has to make a new token with `claude setup-token`, then run `python tools/floss_setup.py KEYFILE --pin PIN` on a computer with the cloud sync. That replaces the shared copy and that computer's own copy. Other computers that already typed the PIN keep the old key until they fetch the new one.
   - Not a fault: the 12-18 and 12-25 printouts have no `checks` section. The colony report became its own email in `2026.12.14.1`.

The only app code that changed since pass 60 is `2026.12.25.2` (Yule and Hanukkah: `yule.js`, `hanukkah.js`, `christmas.js`'s classes renamed to `xc-`, `core.js`, `lite.js`, `app.css`, `index.html`, three harness pages) and a new command-line tool, `tools/merge_helper.py`. This pass read the scripts and the tool, but not the `app.css` change, and saw no fault. The `lite` (59) and `vaccskin` (73) harnesses pass with 0 failures. So do `tools/check_activity_push_cursor.py` (7 passed, 0 failed), `tools/test_dayreport.py` ("All good") and `tools/check_save_counts_flags.py` (PASSED). `node --check` is clean on the five scripts. `merge_helper.py` was not run. This pass changed no code.

The harness run wrote 10 unflagged lines to Bluebarry's 12-26 activity shard (13:48:47Z to 13:50:27Z, 8 `link.scope` and 2 `trail.sealed`) and rewrote `prefs/workbench@desktop-4h65ai7-d565.json` at 08:50:29 -05:00. The 12-26 report will count the 8 `link.scope` lines as actions. They are not a person.

Builds: no new report, so as pass 58 listed them. The tree here is `2026.12.25.2 03f8e9b9`.

Next pass: Bluebarry's 12-23 to 12-26 reports, if Jarvis starts and backfills them. The rest is as pass 58 left it: Isabella's 12-20 and 12-21 reports (`-c6a7`), Blackbarry's 12-17 and later, Jeremy's `a9a8`, then `git fetch`, then the cloud from `2026-12-21T22:14:06Z`. Open items: item 1, and the ones before it unchanged. Pass 53's fix has still not been tested on a push.

## Pass 60: 2026-12-25 (morning, scheduled), 12-24 08:50 to 12-25 08:50

Covered: no new faults. Bluebarry has no 12-23 or 12-24 report and no error shard since 12-18, and nothing listens on 87xx. Its activity shard for 12-25 holds 3 lines, all `link.scope` at 03:09 to 03:10 -05:00 under Maddie Massad, with no recording open. They were written minutes before the Christmas commit, and this pass's harness pages logged the same line on each load, so they are page checks, not a person. `git fetch` brought nothing: `origin/master` is `5ea35b32`, which is HEAD (maliajaff, 12-25 03:13:42 -05:00). It merges `25dfc226`, which pass 58 read, with this computer's own work (`50e4923d`, and `fc9194c0` from 12-23), so the other machines' reports that passes 56 to 58 read through git are now on disk. The cloud (read only, from `2026-12-21T22:14:06Z` on `updated_at`) had 0 `errors` rows and 0 `activity` rows, and the newest `machines.last_seen` is still 12-21 22:23:38Z. C: has 463 GB free.

The only app code that changed since pass 59 is the Christmas theme (`2026.12.25.1`): `christmas.js`, `core.js`, `lite.js`, `app.css`, `index.html` and three harness pages. The `lite` (57) and `vaccskin` (65) harnesses pass with 0 failures. So do `tools/check_activity_push_cursor.py` (7 passed, 0 failed), `tools/test_dayreport.py` ("All good") and `tools/check_save_counts_flags.py` (PASSED). This pass changed no code. The harness run left two traces: 10 more unflagged lines in Bluebarry's 12-25 activity shard (13:50:39Z to 13:52:05Z, 8 `link.scope` and 2 `trail.sealed`), which the 12-25 report will count as actions, and a rewrite of `prefs/workbench@desktop-4h65ai7-d565.json` at 13:52:08Z. The part of its diff that was read is the usual merge of other computers' prefs at server start.

Builds: no new report, so as pass 58 listed them. The tree here is `2026.12.25.1 5ea35b32`. `50e4923d` is also the commit that carries pass 53's fix and everything else since `2026.12.10.1` to the other machines, so a report from a machine that has pulled it is the first real test of those fixes there.

Next pass: Bluebarry's 12-23 to 12-25 reports, if Jarvis starts and backfills them. The rest is as pass 58 left it: Isabella's 12-20 and 12-21 reports (`-c6a7`), Blackbarry's 12-17 and later, Jeremy's `a9a8`, then `git fetch`, then the cloud from `2026-12-21T22:14:06Z`. Open items are unchanged, and pass 53's fix has still not been tested on a push.

## Pass 59: 2026-12-24 (morning, scheduled), 12-23 08:50 to 12-24 08:50

Covered: nothing new. Bluebarry has no 12-23 report, error shard or activity shard, and nothing listens on 87xx. `origin/master` is still `25dfc226`, which passes 57 and 58 read. The cloud (read only, from `2026-12-21T22:14:06Z` on `updated_at`) had 0 `errors` rows and 0 `activity` rows, and the newest `machines.last_seen` is still 12-21 22:23:38Z. No file under `backend`, `web` or `tools` has changed since pass 58. `tools/check_activity_push_cursor.py` (7 passed, 0 failed) and `tools/test_dayreport.py` ("All good") still pass. No code changed.

Builds: as pass 58 listed them.

Next pass: Bluebarry's 12-23 report, if Jarvis starts and backfills it, and its 12-24 report. The rest is as pass 58 left it: Isabella's 12-20 and 12-21 reports (`-c6a7`), Blackbarry's 12-17 and later, Jeremy's `a9a8`, then `git fetch`, then the cloud from `2026-12-21T22:14:06Z`. Open items are unchanged, and pass 53's fix has still not been tested on a push.

## Pass 58: 2026-12-23 (morning, scheduled), 12-22 08:50 to 12-23 08:50

Covered: Bluebarry's 12-21 and 12-22 reports are on disk. Both were written on 12-22 (17:53:52 and 18:18:16 -05:00), both show 0 faults and 0 actions, and both are on build `2026.12.18.3 2b9b8929`. There is no 12-2x error shard or activity shard, and nothing listens on 87xx now. Something imported the app for a short time on the evening of 12-22 and logged nothing. That fits a tool server (see the memory note on tool servers), not a person. Pass 57 said Bluebarry had no 12-21 report, and that was true at 08:50: the 12-21 file is the backfill written at the 12-22 start. `git fetch` moved `origin/master` to `25dfc226` (Rain Younger: `6543d62b` 12-21 10:30 -05:00, then a merge 12-22 10:18). It brings Strawbarry's (`barrylab-d8e8`) 12-10 report: 0 faults, 0 actions, build `2026.12.10.1 2481aea3`, written 12-11 11:28 -05:00. It also brings that machine's data files: curation copies of `sded57ceaa9ab` and `s45965a6b13d3`, 13 DEWEY urethane layer files, 5 KCNT1 layer files, a PTEN layer file, prefs, and 3 sessions. It has no app code and no error shard. Each curation copy holds the same event count as the other shards' copies (993 and 170), so no set was made twice. The cloud was read only (3 GET requests) from `2026-12-21T22:14:06Z` on `updated_at`. It had 0 `errors` rows and 0 `activity` rows, and the newest `machines.last_seen` is still Isabella's 12-21 22:23:38Z. `tools/check_activity_push_cursor.py` (7 passed, 0 failed) and `tools/test_dayreport.py` ("All good") still pass. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-21, 12-22 | Bluebarry | 0 | 0 actions. A short start-up on 12-22 evening wrote both reports |
| 12-10 | Strawbarry (`barrylab-d8e8`) | 0 | 0 actions. The report came by git on 12-21 |
| 12-22 | cloud (all machines) | 0 `errors` rows | 0 `activity` rows |

Builds: Bluebarry `2026.12.18.3 2b9b8929` (up from `2026.12.16.1`). Strawbarry `2026.12.10.1 2481aea3`. The others are as pass 57 listed them.

Next pass: Bluebarry's 12-23 report. Isabella's 12-20 and 12-21 reports (`-c6a7`) when git brings them. Then Blackbarry's 12-17 and later, and Jeremy's `a9a8`. Then `git fetch`, then the cloud from `2026-12-21T22:14:06Z` (on `updated_at`; nothing newer was found). Open items are as pass 57 left them. Pass 53's fix has still not been tested on a push.

## Pass 57: 2026-12-22 (morning, scheduled), 12-21 08:50 to 12-22 08:50

Covered: Bluebarry has no 12-21 report, error shard or activity shard, and nothing listens on 87xx, so Jarvis has not run here since 12-18. `git fetch` moved `origin/master` to `394eda3b` (Isabella Piatek, 12-21 15:50 -06:00, one commit). It brings her Mac's 12-19 report under `-c6a7` (0 faults, 0 actions, build `2026.12.10.1 80b293f8`, written 12-20 14:51:50 -06:00 at her 12-20 start-up). It also brings her 12-20 work: Braces set `brba0c160ca6` under `-c6a7`, bank entry `ac407abaa569`, a workbench file, one session file, and a `-c6a7` copy of curation set `s5998495eac8b`. That copy holds the same 1,717 event ids as all three other shards' copies, so no set was made twice. The commit has no app code and no error shard. Her 12-20 report has still not come: she pushed at 21:50Z, before Jarvis started, and on 12-20 and 12-21 she quit before 18:00. The cloud was read only (5 GET requests) from `2026-12-20T21:12:56Z` on `updated_at`. It had 0 `errors` rows and 27 `activity` rows, all from Isabella's Mac on 12-21, 21:51Z to 22:14:06Z. Its `machines` row is `-c6a7`, `last_seen` 22:23:38Z, `2026.12.10.1+394eda3b`. No other machine has been seen. No file under `backend`, `web` or `tools` has changed since pass 56, and C: has 474 GB free. `tools/check_activity_push_cursor.py` (7 passed, 0 failed) and `tools/test_dayreport.py` ("All good") still pass. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-21 | Bluebarry | 0 | Jarvis did not run: no report, no shard, no activity |
| 12-19 | Isabella's Mac (`-c6a7`) | 0 | 0 actions. Report by git |
| 12-21 | Isabella's Mac (`-c6a7`, cloud only) | 0 `errors` rows | 27 actions. She opened Rain Younger's pooled sets `s69cf561a98cf` and `s655a06b22296` (0 left), ran Braces on the cluster for entry `b2c7aae2765b` (1,717 calls, twice), and opened `vacc:s5998495eac8b` (64 channels) read in place. At 22:08:28Z she committed Braces set `br4aa7fbdcc0` (94 moved, version 2) and saved it twice (confirmed). 2 "stuck" rows at 22:13:49Z and 22:13:54Z (item 1) |

1. **Open, with pass 56's item 1: Braces on a cluster recording waited over 30 s on Isabella's Mac again.** At 22:13:19.8Z and 22:13:21.3Z the server started two "Working in Braces" requests: `GET /api/braces/set/breeed991f37` and `POST /api/braces/run`. At 22:13:49Z the set had waited 30.5 s. At 22:13:54Z the run had waited 34.0 s. Neither had finished. The run's `braces.run` line (148 calls, `where: vacc`) came at 22:14:06Z, about 45 s after it started. Before this, the four "Working in Braces" requests from 22:08 took 3.1 s and 4.1 s.
   - Even the GET reaches the cluster. `api_braces_set` (`backend/app.py`) calls `_braces_session`. For a recording that is not on the computer, that function resolves `vacc:<gid>` and opens it with `_session_for`, over the live link. Every call on the link goes through `vaccio.call`, which holds `_LOCK` for the whole round trip. So reading the set waits for whatever the run is doing on the link at the same moment. This is the mechanism pass 56 described.
   - Side note, not the cause: `_vacc_place_for_gid`'s docstring says to use `REG.all()` and never `REG.by_gid`, but its first line calls `REG.by_gid`. That costs about 0.7 s per call (see the registry note), not 30 s, so this pass left it alone.
   - The Mac runs `2026.12.10.1`, which is older than pass 50's `2026.12.15.1`. The record's last lines are the page's own warnings, which is the old code. No code changed.
2. Pass 56's item 2 (a Mac's shard name changes with its network) is unchanged. Today's rows came under `-c6a7`, the same name as 12-20.

Builds: Bluebarry `2026.12.16.1 2481aea3` (last ran 12-18; nothing listens now). Isabella's MacBook Air `2026.12.10.1`, on `394eda3b` on 12-21. Blackbarry `2026.12.10.1 b2cd49c6`. Jeremy's MacBook Pro (`a9a8`) `2026.11.24.1 31855b61`. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 12-22 report, if Jarvis runs today. Isabella's 12-20 and 12-21 reports when git brings them (`2026-12-2x@isabellas-macbook-air.lo-c6a7.txt`; her next start-up should backfill them). Then Blackbarry's 12-17 and later, and Jeremy's `a9a8` and Strawbarry's reports. Then `git fetch`, then the cloud from `2026-12-21T22:14:06Z` (on `updated_at`; the newest row this pass read). Pass 53's fix is still untested on a push. Open items are as pass 56 left them, with item 1 added to pass 56's item 1.

## Pass 56: 2026-12-21 (morning, scheduled), 12-20 08:50 to 12-21 08:50

Covered: Bluebarry has no 12-20 report, error shard or activity shard, and nothing listens on 87xx, so Jarvis has not run here since 12-18. `git fetch` moved `origin/master` to `80b293f8` (Isabella Piatek, 12-20 14:46 -06:00: `fdfc2c50` and a merge). It brings Isabella's Mac's 12-14 and 12-15 reports under the shard `isabellas-macbook-air.lo-c8ff`, and data files under two shards. The `-c6a7` files date from 11-24 and 11-25 and were not pushed until now: 5 Braces sets, 9 bank entries, 15 sessions (10 of them `r001` and `r002` rat sessions), a copy of curation set `sd8526842fb00` and a workbench file. The `-c8ff` files date from 12-15: Braces set `brba0c160ca6`, a copy of curation set `sded57ceaa9ab`, profile, people and workbench files, and 3 sessions. It brings no app code and no shard. Both curation copies hold the same event ids as every other shard's copy (993 of 993 and 2,641 of 2,641), so no set was made twice. The cloud was read only (7 GET requests) from `2026-12-18T16:37:29Z` on `updated_at`. It had 0 `errors` rows and 101 `activity` rows, all Isabella's Mac on 12-20, 20:50:22Z to 21:12:56Z. Its `machines` row is `isabellas-macbook-air.lo-c6a7`, `last_seen` 21:12:18Z, `2026.12.10.1+80b293f8`. No other machine has been seen. No file under `backend`, `web` or `tools` has changed since pass 55, and C: has 483 GB free. `tools/check_activity_push_cursor.py` (7 of 7) and `tools/test_dayreport.py` ("All good") still pass. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-19, 12-20 | Bluebarry | 0 | Jarvis did not run: no report, no shard, no activity |
| 12-14 | Isabella's Mac (`-c8ff`) | 0 | 0 actions. Build `2026.12.10.1 9229df0f`, written 12-15 16:19:58 -06:00, while the welcome ran |
| 12-15 | Isabella's Mac (`-c8ff`) | 0 | 9 actions, the rows pass 51 read from the cloud. Same build |
| 12-20 | Isabella's Mac (`-c6a7`, cloud only) | 0 `errors` rows | 101 actions. At 20:53:08Z she opened `vacc:sdcedca6715fb` in Xplorefinder: 64 channels, 1,846.6 s, read in place on the cluster. 4 events were imported from `Events.nev`, and she paged 95 windows of 0.5 s. At 21:12:48Z she committed Braces set `brba0c160ca6` (entry `ac407abaa569`, 447 moved, version 4), and at 21:12:56Z she saved it (129 calls, confirmed). 1 "stuck" row (item 1). Her 12-20 report has not come by git, because her push came before the work |

1. **Open, with pass 51's item 2: the Braces bench's profile waited 34.7 s on Isabella's Mac.** At about 21:06:53Z, `POST /api/braces/set/brba0c160ca6/profile` started. The record was filed at 21:07:28Z (34,729 ms). Before it, five "Working in Braces" requests had each finished in 1.4 to 1.9 s. Two more started 4 s and 6 s after it, and both were still running when the record was filed. Her Xplorefinder paging stopped for the same 35 s: one `window.change` came at 21:06:52.8Z and the next at 21:07:28.2Z.
   - The recording is read on the cluster. `api_braces_profile` (`backend/app.py`) sends the window to `vacciomod.braces_profile`. Every live-link call goes through `vaccio.call` (`backend/vaccio.py`), which holds `_LOCK` for the whole round trip (`CALL_TIMEOUT` is 90 s). So one slow answer from the cluster holds up every other VACC request in that process, the window reads included. So does a link that reopens: `call` retries once after a `LinkError`, and a new link may take up to `START_TIMEOUT` (120 s) to start.
   - The record does not say which of these it was. Nothing on this computer can time a Mac's link to the VACC.
   - This is the same machine, the same entry and the same pattern as pass 51's 30 s on `/api/braces/plan`.
   - The record's last line is the page's own warning. That is because the Mac runs `2026.12.10.1`, which is older than pass 50's `2026.12.15.1`. It is the old code.
   - No code changed.
2. **Open, the user's choice: a Mac's shard name changes with its network.** Isabella's Mac has written under `-56af` (11-18 and 11-19), `-c6a7` (11-21 to 11-25), `-c8ff` (12-14 and 12-15) and `-c6a7` again (12-20, in the cloud). It has also written once as `ip0af50ae7.int.uvm.edu-c6a7`. In `origin/master`, the tag `-f987` appears under four host names (`ip0af550d3.int.uvm.edu`, `ip0af5523d.int.uvm.edu`, `ip0af5d200.int.uvm.edu` and `mac.lan`). The tag `-2078` also appears under four (`daphnes-air.home`, `ip0af58640`, `ip0af51b5c` and `ip0af508bf`). Jeremy's MacBook Pro has been `-caa1`, `-1809` and, in the cloud, `-a9a8`. Each Windows host name appears with only one tag.
   - The cause: `shards.real_machine_id()` (`backend/shards.py`) joins `platform.node()` with a tag hashed from `uuid.getnode()`. On a Mac, the host name comes from the network: on campus, DHCP names it `ip0af5….int.uvm.edu`. `uuid.getnode()` reads a network card's hardware address, and macOS can give Wi-Fi a different private address on each network. That last step is the likely reason, but it is not proven.
   - What it costs: nothing is lost, because every reader merges all shards. Isabella's 12-20 Braces commit under `-c6a7` reached the set she made on 12-15 under `-c8ff`. But to Jarvis each new name is a new computer. It gets a new `machines` row, its own run of day reports and stamps, and its own `prefs/*@<shard>` files. Her `-c8ff` copy has its own profile, people and workbench files.
   - The fix is a choice. (a) Write down the first name a computer works out, in a file outside the repo (the user's app-data folder), and use that name from then on. Existing machines would keep their present names, and a fresh clone would too. (b) On macOS, take the tag from the hardware UUID (`ioreg -rd1 -c IOPlatformExpertDevice`) and the name from `scutil --get LocalHostName`. With either one, someone still has to decide which name Isabella's Mac keeps.
   - No code changed.

Builds: Bluebarry `2026.12.16.1 2481aea3` (last ran 12-18; nothing listens now). Isabella's MacBook Air `2026.12.10.1`, on `80b293f8` on 12-20 (its `-c8ff` reports said `9229df0f`). Blackbarry `2026.12.10.1 b2cd49c6`. Jeremy's MacBook Pro (`a9a8`) `2026.11.24.1 31855b61`. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 12-21 report, if Jarvis runs today. Isabella's 12-20 report when git brings it (most likely `2026-12-20@isabellas-macbook-air.lo-c6a7.txt`). Then Blackbarry's 12-17 and later, and Jeremy's `a9a8` and Strawbarry's reports. Then `git fetch`, then the cloud from `2026-12-20T21:12:56Z` (on `updated_at`; the newest row this pass read). Pass 53's fix is still untested on a push. Open items: items 1 and 2, and the ones pass 54 listed: pass 53's item 2 (`rows_errors`), pass 50's item 1 (the user's choice), pass 51's item 2 (now with item 1), pass 50's item 3 with pass 47's item 5 (and pass 34's item 1 and pass 38's item 1), pass 47's item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 55: 2026-12-20 (morning, scheduled), 12-19 08:50 to 12-20 08:50

Nothing new. Bluebarry has no 12-19 report, error shard or activity shard, and nothing listens on 87xx, so nobody ran Jarvis here on 12-19. `git fetch` left `origin/master` at `2b9b8929`, which is HEAD (maliajaff, 12-19 15:00, one file: Sexton's `v3/ds_review/DS_review_2026-12-18.html`, no app code), so no other machine's report came. The cloud, read only (3 GET requests) from `2026-12-18T16:37:29Z` on `updated_at`, had 0 `errors` rows, 0 `activity` rows, and only Bluebarry's 12-18 16:37:29Z `machines` row (`2026.12.16.1+2481aea3`), so no other machine has been seen. No file under `backend`, `web/js` or `tools` has changed since pass 54, and C: has 485 GB free. No code changed.

Next pass: as pass 54 left it, cloud from `2026-12-18T16:37:29Z`. Pass 53's fix is still untested on a push, because Bluebarry has not pushed from a server on `2026.12.18.1` or later.

## Pass 54: 2026-12-19 (morning, scheduled), 12-18 08:50 to 12-19 08:50

Covered: Bluebarry's 12-18 report (0 faults, 222 actions, build `2026.12.18.3 2481aea3`, written 19:54:48, person Maddie Massad), its error shard and its activity shard. The error shard's 6 rows are all `test: true`: five `ui/mode.bounce` from the `foldkeep`, `spancentre` and `stratacheck` harnesses on 8791, and one `selftest`. The 222 actions are 252 rows less 30 sealed ones. Only 7 rows are a person's: from 10:21 to 10:25 Maddie opened KCNT1 m522 s2 from `\\netfiles03` in Xplorefinder and switched pane 1 to video. The other 245 rows come from another session's harnesses on 8791 (11:06 to 11:33). They are filed under Maddie with no `test` flag. There are no "stuck" rows. HEAD is now `eb6fa261` (maliajaff, 12-18 23:30). It merges `4b974314`, which pass 53 read, and `60744ba1` (IED Forms code and `Lab Figures/`, no app code). `git fetch` left `origin/master` at `eb6fa261`, so no other machine's report came. The cloud was read only (5 GET requests, 2 of them refused for a wrong column name) from `2026-12-17T22:19:11Z` on `updated_at`. It had 6 `errors` rows, the same 6 harness rows, and 210 `activity` rows, all Bluebarry's. The newest `machines` row is Bluebarry's, at 12-18 16:37:29Z, so no other machine has been seen. C: has 519 GB free and the page file is 9.7 GB, so pass 53's item 3 is settled. No code changed.

1. **Pass 53's fix has not been tested on a push yet. The 12-18 losses are the old code.** 43 of 12-18's lines are not in the cloud. One is the 15:21:37Z sealed batch `df7bf7293e` from Maddie's own session. The other 42 are harness lines written from 16:22:58Z to 16:32:19Z. Every row in the cloud has `updated_at` equal to its `at`, not its `written`. So the pusher was the old 8733 server (`2026.12.16.1`, pid 44436). It read the harness server's lines from the shared shard and sent them by `at`, and harness servers run no cloud loop. That is the race pass 53 fixed. The stamping half works: 245 of the 252 lines carry `written`. Their `written` stamps are older than `last_push` (16:37:29Z), so a server on the new code will not send them either. Only a full push would. `tools/check_activity_push_cursor.py` (7 of 7), `tools/test_dayreport.py` ("All good") and `tools/check_save_counts_flags.py` (PASSED) still pass on this tree.
2. **The 12-18 report was written at 19:54 by a process that did not push.** Its build is `2026.12.18.3`. `cloud_state.json` was last written at 11:41, and nothing listens on 8733 now. A harness server skips the report loop, so this was most likely another session's tool importing `backend.app` (see the 11-28 note on tool servers). It is not a fault.

Builds: Bluebarry `2026.12.16.1 2481aea3` on 8733 until the afternoon of 12-18. Nothing listens now. Blackbarry `2026.12.10.1 b2cd49c6`. Jeremy's MacBook Pro (`a9a8`) `2026.11.24.1 31855b61`. Isabella's MacBook Air (`c8ff`) `2026.12.10.1 9229df0f`. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 12-19 report. Then Blackbarry's 12-17 and later, Isabella's `c8ff`, Jeremy's `a9a8` and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-18T16:37:29Z` (on `updated_at`). Once Bluebarry pushes from a server on `2026.12.18.1` or later, check that the cloud's `updated_at` matches `written` and that every new sealed id is in the cloud. Open items are as pass 53 left them, without its item 3: its item 2's `rows_errors` note, pass 50's item 1 (the user's choice), pass 51's item 2, pass 50's item 3 with pass 47's item 5 (and pass 34's item 1 and pass 38's item 1), pass 47's item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 53: 2026-12-18 (morning, scheduled), 12-17 08:50 to 12-18 08:50

Covered: Bluebarry's 12-16 report, backfilled on 12-17 at 16:54:34 by `2026.12.16.1 2481aea3` (0 faults, 5 actions, Maddie Massad). That is 7 rows less the 2 sealed ones, so pass 51's fix works on the running server. Also covered: Bluebarry's 12-17 report (0 faults, 26 actions, written 18:14:34) and its activity shard. There is no 12-16 or 12-17 error shard. Jarvis was started on 12-17 at 16:52:56 (pid 44436, `start.py`) and still listens on 8733. Port 8771 is still another session's Sexton Localizer. `git fetch` moved `origin/master` to `4b974314` (Shahriar on Blackbarry, 12-17 16:50). It brings Blackbarry's 12-11 to 12-16 reports and stamps, curation files for four sets, prefs and session files, and 16 event-bank files. It brings no app code and no shard. HEAD is still `2481aea3`, with passes 47 to 52 left uncommitted. The cloud was read only (6 GET requests), from `2026-12-16T19:50:52Z` on `updated_at`. It had 0 `errors` rows and 59 `activity` rows. Bluebarry has 28, one fewer than its shard (item 2). Blackbarry has 31. No other machine has been seen since pass 52. One fix (item 2, `2026.12.18.1`). **The C: drive is full** (item 3).

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-16 | Bluebarry (Maddie Massad) | 0 | Report backfilled at the 12-17 start-up: 5 actions, the 2 sealed rows left out. Pass 52 read its rows |
| 12-17 | Bluebarry (Maddie Massad) | 0 | 26 actions (29 rows less 3 sealed). 2 "stuck" rows at the 16:53 start-up: `GET /api/registry` 34.2 s and `POST /api/csc/open` 32.2 s. That is pass 34's item 1. Opened KCNT1 m522 s2 from `\\netfiles03` in Seahorse at 21:55:12Z. Then 21 rows from the Root Canal tab (item 1) |
| 12-17 | Blackbarry (Angelina Woychosky; cloud only) | 0 `errors` rows | 31 actions, 21:55Z to 22:01:48Z, build `2026.12.10.1+b2cd49c6`. Curated the KCNT1 m577 s1 pool `s5998495eac8b` from `\\netfiles03` (`curation.open` "left 475", down from 1,043 on 12-09). 1 "stuck" row at 21:57:47Z: 33 s for "Reading a stretch of the recording, 1314.3 s to 1315.1 s of 32 channels". That is a first read over the network share, as in pass 50's 17:13 row |
| 12-11 to 12-16 | Blackbarry (Angelina) | 0 | Reports by git: 12, 0, 0, 0, 0 and 0 actions, build `2026.12.10.1 b2cd49c6`. From 12-12 on, Jarvis was running but nobody used it (each report was written at 18:03). Pass 47's cloud read covered the 12-11 rows |

1. **Pass 50's item 1 again: the Root Canal tab took over 30 s to open on Bluebarry.** At 17:00:42, `GET /api/rootcanal/workflows` had waited 32.6 s. At 17:02:01 one scan filed 20 rows: a 1.0 s long task and 19 `GET /api/rootcanal/workflow/<id>` requests, each waiting 31 s. 14 of the 19 had no line from the server, so they were still queued in the browser behind its six connections. This is the same shape as 12-14. The cause and the four ways to fix it are in pass 50's item 1, and the choice is still the user's. Pass 50's `2026.12.15.1` works here: the records carry the server's lines, not the page's own warnings. No code changed.
2. **Fixed: activity lines written after a push started never reached the cloud (`2026.12.18.1`, needs a restart).** Bluebarry's 12-17 sealed batch `fabef9ca2d` (`at` 21:55:55.429Z) is on disk but not in the cloud's `activity` table (checked by id). This pass compared every Bluebarry line since 12-01 with the cloud. 833 of 834 are up there, and this one is the only line missing. Here is the cause. `Sync.push` (`backend/cloudsync.py`) sends a row only if its `updated_at` is after `last_push`, the time the last push *started*. `rows_activity` set `updated_at` to the line's `at`, which the page stamps. `/api/trail` stamps a batch with `start`, its first click (`web/js/trail.js`), and posts it 60 s later (`FLUSH_MS`). Pushes run at least every 60 s while someone is working (`PUSH_EVERY`), and 6 s after a write. So if any push starts inside that minute, the batch falls behind the cursor and is never sent. That makes the trail in the cloud (`tools/trail_read.py --cloud`) incomplete. Server-stamped lines have the same race, but within one second, because `provenance()["at"]` is cut to the second.
   - The fix: `Store.record_activity` (`backend/store.py`) now stamps each line `written`, the server's UTC time to the microsecond. `rows_activity` sends `written` as `updated_at`, falling back to `at` for lines written before the fix. `at` still means when the thing happened, and `tools/trail_read.py` is unchanged.
   - The trail is another session's uncommitted work (`backend/trail.py` and `web/js/trail.js` are untracked, and there are edits in `store.list_activity`, `rows_activity`'s `trail=True` line and `app.py`'s `/api/trail`). This pass's edits are on separate lines: the body of `record_activity`, and the `updated_at` line of `rows_activity`.
   - The check: the new `tools/check_activity_push_cursor.py` writes lines through the real Store into a temporary folder and pushes them through the real `Sync.push`, against a fake database. Its 4 cases are a batch stamped 60 s before a push and written after it, a line written before the push, a server-stamped line in the same second as a push, and an old line with no `written`. It passes 7 of 7 with the fix, run twice. It gives 5 passed and 2 failed with either half of the fix taken out. Each half was patched out in a separate process (`written` stripped at the append, or `rows_activity` going by `at`), so no file changed. `tools/test_dayreport.py` ("All good") and `tools/check_save_counts_flags.py` (PASSED) still pass.
   - **For the user:** `fabef9ca2d` stays only on Bluebarry. A full push (`Sync.push(full=True)`) would send it. This pass does not write to the cloud.
   - **Open:** `rows_errors` also sets `updated_at` from `at`, so an error row can fall within a second behind a push in the same way. No error row is known to be missing, so it is left alone.
3. **The C: drive is full: about 27 MB free at 09:00, and falling slowly.** My first command to hit it failed at about 08:58 with ENOSPC. Here is what this pass found and did.
   - This pass ran `tools/test_twomachines.py`. It copies all of `GUI_logs` (28.2 GB, 35,555 files) into `%TEMP%`, and its `copytree` (line 62) is outside its `try`, so a failed copy is never removed. It stopped after 71 files. This pass removed that leftover (`%TEMP%\barry-2m-yy89odeo`, its own), which freed 26 MB. So the drive was already nearly full before the test ran. That test must not be run in a pass.
   - The two large packs in `.git/objects/pack` (2.0 and 1.8 GB) show 08:51:11, the time of the fetch. Their indexes date from 11-04 and 11-29, so the fetch only refreshed their times. Git did not fill the drive.
   - Nothing larger than 200 MB was written under `C:\Users\Z390` in the last day, except Docker's `ext4.vhdx` (2.4 GB, 12-17 15:17), `AppData\Local\Jarvis\cno_battery\ds_v6.pkl` (0.4 GB, 12-17) and another session's transcript (0.3 GB). What used the space is not known.
   - No file under `GUI_logs` has been written today, so nothing there has been emptied. **For the user:** free space on C:. Jarvis (pid 44436) is running and writes `GUI_logs`, and a write that opens a file for writing on a full disk can leave it empty. This pass deleted nothing else.

Builds: Bluebarry `2026.12.16.1 2481aea3` (since 12-17 16:52). Blackbarry `2026.12.10.1 b2cd49c6`. Jeremy's MacBook Pro (`a9a8`) `2026.11.24.1 31855b61`. Isabella's MacBook Air (`c8ff`) `2026.12.10.1 9229df0f`. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`. The fix is `2026.12.18.1`. Jarvis must be restarted for it, because the server writes the lines and pushes them. Until then, a sealed batch can still stay behind.

Next pass: first check free space on C:, and read item 3. Then Bluebarry's 12-18 report, and Blackbarry's 12-17 and later when git brings them. Then Isabella's `c8ff`, Jeremy's `a9a8` and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-17T22:19:11Z` (on `updated_at`; the newest stamp this pass read, Bluebarry's `machines` row). After a restart on `2026.12.18.1`, compare Bluebarry's `trail.sealed` ids on disk with the cloud. Open items: item 2's `rows_errors` note, pass 50's item 1 (the user's choice), pass 51's item 2, pass 50's item 3 with pass 47's item 5 (and pass 34's item 1 and pass 38's item 1), pass 47's item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 52: 2026-12-17 (morning, scheduled), 12-16 08:50 to 12-17 08:50

Covered: Bluebarry's 12-15 report, backfilled on 12-16 at 14:39:35 by `2026.12.16.1 2481aea3` (0 faults, **0 actions**, person Maddie Massad). That day's shard holds only pass 50's 8 `trail.sealed` harness rows, so pass 51's fix works on the running server (HEAD's `dayreport.py` would have counted 8). Bluebarry's 12-16 activity shard (7 rows) has no error shard, and there is **no 12-16 report**. Jarvis started at 14:38 (feed "Ready" at 19:38:08Z), was last seen in `machines` at 19:50:52Z, and nothing listens on 8733 now. Port 8771 is another session's Sexton Localizer again. That is the second day running that Jarvis was closed before six. The Claude session working at that time (`330367c7`, DS figures) did not start or stop it, so a person most likely opened and closed it. The report will be backfilled at the next start. `git fetch` left `origin/master` at `9229df0f`, so no other machine's report came. HEAD is still `2481aea3`, with passes 47 to 51 left uncommitted. The cloud, read only (6 GET requests), from `2026-12-15T22:36:02Z` (on `updated_at`) had 0 `errors` rows and 8 `activity` rows. 1 is Isabella's 22:36:02Z `braces.run`, which pass 51 read. 7 are Bluebarry's 12-16 rows, the same as its shard. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-15 | Bluebarry | 0 | 0 actions. Pass 51's `2026.12.16.1` left out the 8 sealed harness rows |
| 12-16 | Bluebarry (Maddie Massad; no report yet) | 0 | 5 actions plus 2 sealed rows. Opened KCNT1 m522 s2 from `\\netfiles03` in Seahorse at 19:39:05Z. 2 "stuck" rows at the 14:38 start-up: `GET /api/registry` 34.3 s and `POST /api/csc/open` 32.3 s. That is pass 34's item 1 (start-up), with a first open over the network share beside it |
| 12-16 | Jeremy Barry's MacBook Pro (new shard `jeremy-barrys-macbook-pr-a9a8`, cloud only) | 0 `errors` rows | A `machines` row only: first seen 18:36:01Z, `last_seen` 18:35:55Z (its own clock, 6 s behind), build `2026.11.24.1+31855b61`. No activity rows. Its only earlier rows are from 11-02, under the old host name `Jeremy-Barrys-MacBook-Pro-191.local` |

1. **The two 12-16 stuck rows say "The Sessions view", but the rows are filed under `view: seahorse`.** This is not a fault. `scan()` (`web/js/solid.js`) names the view a request started in (`f.view`, Sessions, the view a page opens on). `stuck()` files the row under the view showing when it fires (`BARRY.state.view`). The person had moved to Seahorse by then. So read the message for where the request came from and the row's `view` for where the person was. No code changed.

Builds: Bluebarry `2026.12.16.1 2481aea3` (12-16 afternoon, not running now). Jeremy's MacBook Pro (`a9a8`) `2026.11.24.1 31855b61`. Isabella's MacBook Air (`c8ff`) `2026.12.10.1 9229df0f`. Blackbarry `2026.12.10.1 b2cd49c6`. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`. Pass 51's checks still pass on this tree: `tools/test_dayreport.py` ("All good"), `tools/check_save_counts_flags.py` (PASSED), `tools/test_curation_tools.py` ("all passed"), and `node --check web/js/solid.js` is clean.

Next pass: Bluebarry's 12-16 report (backfilled at the next start-up) and 12-17. Isabella's `c8ff`, Jeremy's `a9a8`, Blackbarry's 12-11 and later, and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-16T19:50:52Z` (on `updated_at`; the newest row this pass read). Open items are as pass 51 left them: its item 2, pass 50's item 1 (the user's choice) and item 3 with pass 47's item 5 (and pass 34's item 1 and pass 38's item 1), pass 47's item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 51: 2026-12-16 (morning, scheduled), 12-15 08:50 to 12-16 08:50

Covered: there is no Bluebarry report for 12-15 (item 1). Bluebarry's 12-15 activity shard holds only pass 50's 8 harness rows, and there is no 12-15 error shard. `git fetch` left `origin/master` at `9229df0f`, so no other machine's report came. HEAD is still `2481aea3`, with passes 47 to 50 left uncommitted. Other sessions' uncommitted work is also in the tree: the weekly and colony reports (`2026.12.11.1`, `2026.12.14.1`) and the click trail (`backend/trail.py`, `web/js/trail.js`, `tools/trail_read.py`, untracked, with edits in `store.py`, `toolfeed.py` and `app.py`). This pass did not touch their files. The cloud, read only (6 GET requests), from `2026-12-14T22:14:47Z` (on `updated_at`) had 0 `errors` rows and 18 `activity` rows. 1 is Bluebarry's 12-14 22:14:47Z `panel.change`, which pass 50 read. 8 are pass 50's harness rows. 9 come from a new shard, Isabella Piatek's MacBook Air (item 2). One fix (item 3, `2026.12.16.1`).

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-15 | Bluebarry | 0 | No report written (item 1). Its only activity rows are pass 50's 8 `trail.sealed` harness rows, 14:00Z to 14:03Z |
| 12-15 | Isabella's MacBook Air (cloud only, new shard `isabellas-macbook-air.lo-c8ff`, `2026.12.10.1+9229df0f`) | 0 `errors` rows | 9 actions, 22:18Z to 22:36Z. A first opening: the welcome ran from 22:18:43Z to 22:20:57Z (VACC found 12 recordings: KCNT1 9, PTEN 2, DEWEY 1). 1 "stuck" row in the ToolKit at 22:35:46Z, then `braces.run` at 22:36:02Z (item 2) |

1. **Bluebarry wrote no 12-15 report because Jarvis was not running at six.** Nothing listens on 8733 now. The server pass 50 found (pid 47064, started 12-14 10:57:50) is gone. Bluebarry's `machines` row was last seen at 12-15 20:21:12Z (15:21 here), still `2026.12.12.1+2481aea3`. So Jarvis stopped between 15:21 and 18:00. Nothing on this computer says why, and no fault was filed. Port 8771 belongs to another session's Sexton Localizer (`Tool development/Sexton BroadBand/Sexton Localizer/server.py`), not Jarvis. The report loop backfills any day of the past week that has records, so 12-15's report will be written when Jarvis next starts. On HEAD's `dayreport.py` it will count pass 50's 8 harness rows as actions. With item 3's fix it will count 0.
2. **Open (not measured): Braces' plan took 30 s on Isabella's Mac.** At 22:35:46Z the ToolKit filed "has been waiting 31 s for the server; the server says: Working in Braces" for `POST /api/braces/plan` (31,029 ms). The feed lines in the record show a "Working in Braces" request just before it, from 22:29:39Z to 22:30:08Z, which took 30.3 s. Two earlier ones, at 22:22:25Z, took 3.6 s and 3.5 s. The run that followed was `braces.run` on entry `ac407abaa569` (1,015 events, 64 channels, from version `ee185b367902`, `where: vacc`), so this Mac has no copy of the recording and reads it over the VACC link. `_braces_session` opens that recording with `_session_for`, which keeps opened sessions in `_SESSIONS`. So the second 30 s was probably not the recording being opened again. The time is more likely in `_vacc_place_for_gid` or in reading the bank entry (`_lock_braced_good`, `_pool_counts`). Nothing here can time a Mac's link to the VACC, so the code is left alone. That Mac runs `9229df0f`, which does not have pass 50's fix, so the record's lines still end with the page's own warning. That is the old code.
3. **Fixed: the end-of-day report counted sealed click-trail batches as actions (`2026.12.16.1`, needs a restart).** `_dayreport_write` (`backend/app.py`) gives `dayreport.build` this computer's raw activity files, not `list_activity`. Every other reader skips `trail.sealed` (`list_activity`'s `trail=False`, the cloud queries in `app.py`, and `toolfeed`). This one did not. So each sealed batch counted in "N action(s) logged", and next to a fault it printed as a line holding the batch's whole ciphertext. The trail sends a batch each minute that someone works, and sooner when 400 events fill one or the page is hidden. So about 5 of the 30 lines in the 5 minutes before a fault could be these, each one long enough to bury the person's real actions. Now `build` skips the action `SEALED_ACTION = "trail.sealed"` (`backend/dayreport.py`). The constant is written out there, not imported from `trail.py`, so the fix stands even if the trail is never committed. `tools/test_dayreport.py` gets three checks: the count, no sealed line or ciphertext printed, and a report with the trail reading the same as one without it. They fail 3 of 3 with HEAD's `dayreport.py`, loaded in place of the module, and pass with the fix, run twice. `tools/check_dayreport_backfill.py` and `tools/check_dayreport_race.py` still pass. They wrote nothing under `GUI_logs`. `tools/check_save_counts_flags.py` (PASSED) and `tools/test_curation_tools.py` ("all passed") still pass. **For the user:** the click trail has no CHANGELOG entry yet, so this one says only "sealed lines (`trail.sealed`)". Reword it when the trail is announced.

Builds: Bluebarry `2026.12.12.1 2481aea3` (not running since 12-15 afternoon). Isabella's MacBook Air (`c8ff`) `2026.12.10.1 9229df0f`. Blackbarry `2026.12.10.1 b2cd49c6`. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`. The fix is `2026.12.16.1`. Jarvis must be restarted for it, because the server writes the report. A report written by an older server still counts sealed rows.

Next pass: Bluebarry's 12-15 report (backfilled at the next start-up) and 12-16. Isabella's `c8ff`, Blackbarry's 12-11 and later, and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-15T22:36:02Z` (on `updated_at`; the newest row this pass read). Open items: item 2, pass 50's item 1 (the user's choice) and item 3 with pass 47's item 5 (and pass 34's item 1 and pass 38's item 1), pass 47's item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 50: 2026-12-15 (morning, scheduled), 12-14 08:50 to 12-15 08:50

Covered: Bluebarry's 12-14 report (0 faults, 44 actions, build `2026.12.12.1 2481aea3`, person Maddie Massad; no 12-14 error shard) and its activity shard. The 8733 server was restarted on 12-14 at 10:57:50 (pid 47064, still the only Jarvis listening here), so pass 47's `2026.12.12.1` runs on Bluebarry now. HEAD is still `2481aea3`, with passes 47 to 49 left uncommitted. Another session's uncommitted `2026.12.11.1` and `2026.12.14.1` (the weekly and colony reports) are in the tree too. This pass did not touch their files. `git fetch` left `origin/master` at `9229df0f`, so no other machine's report came. The cloud, read only, from `2026-12-11T20:00Z` (on `updated_at`) had 0 `errors` rows and 44 `activity` rows, all Bluebarry's 12-14, the same rows as its shard. No other machine has been seen since Strawbarry at 12-11 20:08Z. Bluebarry's `last_push` is 12-15 01:54Z, so it is syncing. One fix (item 2, `2026.12.15.1`).

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-14 | Bluebarry (Maddie Massad) | 0 | 44 actions. 19 "stuck" rows. 18 came from the Root Canal tab at 11:25 and 11:26, right after a page load at 11:24 (items 1 to 3). 1 came at 17:13 in Xplorefinder: `POST /api/csc/window` took 31.4 s on KCNT1 m522 s2, which is read from `\\netfiles03`. At the same time the overview strip (14.3 s) and two other stretches (15.0 s and 14.9 s) were being read from that share. That is a first open over the network, not a fault |

1. **Open (measured): the Root Canal tab takes 40 s or more to open on Bluebarry.** At 11:24:42 the ToolKit view asked for `GET /api/rootcanal/workflows`, which answered after 34.6 s. Then the tab (`loadList` in `web/js/rcworkflow.js`) asks for every workflow that has run, all at once, with one `GET /api/rootcanal/workflow/<id>` each, for the strips' pictures. 41 workflows have run. At 11:26:11, 17 of those requests had waited 33 s. 13 of the 17 had no line from the server at all. The server names a running request after 1 s (`SHOW_AFTER_S` in `backend/feed.py`), so those 13 were still waiting in the browser for one of its six connections to the server. This pass timed the routes in a separate process with Flask's test client. It was read only, and nothing in `GUI_logs` changed.
   - The list took 45.2 s in a new process, while that process's start-up warmers were still running. Later calls took 18.1 s and 15.1 s.
   - The 41 workflow reads, one at a time, took 22.3 s in all. The slowest was `6fa7fef7b7a3` at 1.3 s. Run all at once from threads, they took 24.7 s, and the median one waited 22.4 s.
   - The time goes into `Artifacts.payload` (`backend/artifacts.py`). Every call reads the version's JSON again and works out its sha1 digest again. The list makes 181 such calls, 4.4 per workflow: `_wf_row` reads the newest payload, `_wf_last_run` reads it again, and `_wf_current` reads the last run of each workflow that a definition `uses`. The 41 reads make 230, because `api_rootcanal_workflow_one` reads every version for the lineage. The 41 workflows hold 114 payloads, 65 MB in all. Reading each one once takes 7.8 s: 2.3 s to parse and 5.5 s for the digest. The newest version of one workflow takes 110 ms. `Artifacts.get` takes 6.5 ms. Jarvis is one Python process, so this work also slows every other request while it runs.

   Fixing this is a choice, so the code is left alone. (a) Remember a payload's verified digest by its file path, modification time and size. The files are written once and named by their digest, so each would be checked once per process. That removes about 70% of the cost, everywhere artifacts are read. (b) Read each payload once per request in `_wf_row` and `api_rootcanal_workflow_one`. (c) Have the tab load the strips one or two at a time, so the person's own requests are not queued behind 41 others. (d) Put what a strip needs into the list, so the tab does not need to ask for each workflow. (a) changes the artifact store, which every tool uses. (c) and (d) change how the tab loads.
2. **Fixed: a "stuck" record's feed lines were mostly the page's own warnings (`2026.12.15.1`, page reload).** Each stuck record carries the last 20 feed lines, so it shows what the server was doing (`stuck()` in `web/js/solid.js`). The page's own "has been waiting" warnings were among those lines, including the ones the same scan had just said. The first record at 11:25:17 held 19 server lines and its own warning. Over the 17 records filed at 11:26:11, the server's share fell to 3 lines of 20, and ten records were cut at 4,000 characters. Now `stuck()` says its warning with `kind: 'stuck'` and leaves those lines out. It takes the last 60 lines and keeps the newest 20 of what is left. The page's Stopped and Back lines stay. A new section in `web/_dev/solid.html` files three spinners that are 40 s old in one scan. With HEAD's `stuck()` (pass 47's `lastLiveLine` change left in), it gives 85 passed and 1 failed, because the records carried 1, 2 and 3 of the warnings. With the fix it gives 86 of 86, run twice. `node --check` is clean. This changes only what a record carries, not when one is filed.
3. **Pass 47's item 5, a step further.** On Bluebarry at 11:24:41, "Working out which recordings the VACC can read" (`/api/vacc/knows`) took 30.0 s. It ran beside the Root Canal list (item 1) and "Reading the recording list" (12.5 s). This pass timed the route's local parts with nothing else running, and they take about 1.1 s: `REG.all()` 1.0 s, `drive_map` (`net use`) 0.06 s, matching 2,052 recordings 0.01 s, and `vaccmod.status()` 0.04 s. `_vacc_staged` was not timed, because it walks the cluster. Its docstring puts its matching at about 2 s. So on 12-14 the route most likely spent its 30 s waiting behind other work in the same process, not on its own work. Strawbarry's 38.9 s on 12-11 is still not explained, and nothing shows what else was running there at the time.
4. **This pass's own rows.** The four `solid` harness runs (port 8791, sharing the same `GUI_logs`) wrote 8 `trail.sealed` rows into Bluebarry's 12-15 activity shard, from 14:00:10Z to 14:03:10Z. They are filed under Maddie Massad, with no `test` flag. Bluebarry's 12-15 report will count them as actions. They are not a fault. The timing probes for items 1 and 3 wrote no activity or error rows. `tools/check_save_counts_flags.py` (PASSED) and `tools/test_curation_tools.py` ("all passed") still pass on this tree.

Builds: Bluebarry `2026.12.12.1 2481aea3` since 12-14 10:57. Blackbarry `2026.12.10.1 b2cd49c6`. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`. The fix is `2026.12.15.1`, and a page reload is enough for it. Until a page reloads, a stuck record's lines can still hold the page's own warnings. That is the old code.

Next pass: Bluebarry's 12-15 report (with item 4's 8 rows in its count). Blackbarry's 12-11 and later and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-14T22:14:47Z` (on `updated_at`; the newest row this pass read). Open items: item 1 (the user's choice), item 3 with pass 47's item 5 (and pass 34's item 1 and pass 38's item 1), pass 47's item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 49: 2026-12-14 (morning, scheduled), 12-13 08:50 to 12-14 08:50

Nothing new. Bluebarry's 12-13 report has 0 faults and 0 actions (person Maddie Massad, build `2026.12.10.1 2481aea3`), and there is no 12-12 or 12-13 error or activity shard. The 8733 server (pid 44972, started 12-11 11:30) is still the only Jarvis listening here, so pass 47's `2026.12.12.1` is still not running on this copy. HEAD is still `2481aea3`, with passes 47 and 48 left uncommitted. Pass 47's checks still pass on this tree (`tools/check_save_counts_flags.py` PASSED, `tools/test_curation_tools.py` "all passed", `node --check web/js/solid.js` clean). `git fetch` left `origin/master` at `9229df0f`. The cloud, read only, from `2026-12-11T20:00Z` (on `updated_at`) had 0 `errors` rows and 0 `activity` rows, and no `machines.last_seen` is newer than Strawbarry's 12-11 20:08Z. Bluebarry's `last_push` is still 12-11 16:44Z. No code changed.

Next pass: Bluebarry's 12-14 report. Blackbarry's 12-11 and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-11T20:00Z` (on `updated_at`). Open items are as pass 47 left them: its item 5 (with pass 34's item 1 and pass 38's item 1), its item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 48: 2026-12-13 (morning, scheduled), 12-12 08:50 to 12-13 08:50

Nothing new. Bluebarry's 12-12 report has 0 faults and 0 actions (person Maddie Massad), and there is no 12-12 error or activity shard. Its build line, `2026.12.10.1 2481aea3`, is what the 8733 server (pid 44972, still the only Jarvis listening here) read when it started on 12-11 at 11:30. `store._code_version()` caches it for the life of the process, so this copy does not run pass 47's `2026.12.12.1` yet. HEAD is still `2481aea3`, with pass 47's fix and section left uncommitted. Its checks still pass on this tree (`tools/check_save_counts_flags.py` PASSED, `tools/test_curation_tools.py` "all passed", `node --check web/js/solid.js` clean). `git fetch` left `origin/master` at `9229df0f`, which pass 47 read. The cloud, read only, from `2026-12-11T19:59Z` (on `updated_at`) had 0 `errors` rows and 1 `activity` row: Strawbarry's 19:59:12Z `curation.save`, which pass 47 already read. No machine has been seen since Strawbarry at 12-11 20:08Z. Bluebarry's `last_push` is 12-11 16:44Z, and that is right, because nothing has been done here since. No code changed.

Next pass: Bluebarry's 12-13 report. Blackbarry's 12-11 and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-11T20:00Z` (on `updated_at`). Open items are as pass 47 left them: its item 5 (with pass 34's item 1 and pass 38's item 1), its item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 47: 2026-12-12 (morning, scheduled), 12-11 08:50 to 12-12 08:50

Covered: Bluebarry's 12-11 report (0 faults, 70 actions, build `2026.12.11.1 2481aea3`, person Maddie Massad; no 12-11 error shard) and its activity shard. HEAD moved to `2481aea3` (maliajaff, 12-11 10:59 to 11:19, a pull, merge and push done on Bluebarry, not by this pass). `34de1d47` commits pass 46 and moves `3D Plots/` and `Cell Analysis/` under `Arcive/`. `a70ec036` merges Blackbarry's 12-07 and 12-08 reports. `7d93b3e2` is app code: "Spotter: group filter; bank Doppler runs that landed before auto-banking", with no CHANGELOG entry of its own (item 4). Pass 45's `b29a6acb` is on origin now. `git fetch` moved `origin/master` to `9229df0f` (Shahriar on Blackbarry, 12-11 12:28 to 15:24). It brings Blackbarry's 12-09 and 12-10 reports and stamps, curation files for four sets, 16 event-bank files (item 4), and prefs and session files. It brings no shard and no app code. The cloud, read only, from `2026-12-09T19:16Z` (on `updated_at`) had 0 `errors` rows and 1,095 `activity` rows. Blackbarry has 306 (12-10 21:24Z to 12-11 19:23Z, Angelina). Bluebarry has 342: 2 from 12-09, pass 45's 270 harness rows from 12-10, and the 70 from 12-11, which arrived once it synced (item 6). **Strawbarry** has 447 from 12-11, 16:26Z to 19:59Z (Maddie Massad 353, Sylvia Clouse 83, Daphne Lyons 11). Its reports have not come by git since 11-19. Two fixes (items 1 and 2, `2026.12.12.1`).

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-09 | Blackbarry (Angelina Woychosky) | 0 | 306 actions. Build `2026.11.30.1 3257d72f`, written 12-10 16:26. Its rows were read from the cloud in pass 45 |
| 12-10 | Blackbarry (Angelina) | 0 | 294 actions. The report says `2026.12.10.1 b2cd49c6`, the build when it was written (12-11 14:23). The 12-10 session ran `2026.11.30.1 3257d72f`, which does not have pass 45's fix. Curated the m577 s1 pool `s5998495eac8b` from 21:27Z to 22:16Z (opened "left 749") and saved "1,717 of 1,717 decided, confirmed". That is the old count (item 3). 14 "stuck" rows. 8 were at the 21:25Z start-up (`registry` 34.2 s, `prefs`, `csc/open`, `layers`, `bank`, `toolkit/scopes`, `toolkit/bad-channels`, `curation`): pass 34's item 1. 6 were at 21:49:50Z while curating (`session/state` 33.3 s, `csc/window`, `POST /api/link`, `.../label`, and two spinners): pass 38's item 1. One spinner quoted the page's own words (item 2) |
| 12-11 | Bluebarry (Maddie Massad) | 0 | 70 actions. 1 "stuck" row: the page froze for 1.0 s in Xplorefinder at 11:11, as IED set `s45965a6b13d3` opened. It is a long task just over the 1 s floor. 16 `doppler.autobank` rows and `doppler.backlog` "banked 16" at 11:31 to 11:34 (item 4) |
| 12-11 | Blackbarry (cloud only) | 0 `errors` rows | 12 rows at 19:21Z to 19:23Z: a start-up with 7 "stuck" rows (`registry` 34.6 s, `csc/open`, `prefs`, `toolkit/scopes`, `toolkit/bad-channels`, `curation`, the step loader), pass 34's item 1. Its report has not come |
| 12-11 | Strawbarry (cloud only, `2026.12.10.1 2481aea3`) | 0 `errors` rows | 447 actions. Sylvia Clouse saved IED set `s45965a6b13d3` "61 of 170, not confirmed" (item 1). Maddie curated `sded57ceaa9ab` from 17:32Z to 19:59Z and saved "435 of 993, confirmed": pass 45's fix at work (the cloud holds 495 likely-garbage and 63 likely-spike flags there). 5 "stuck" rows. 4 were at the 16:27Z start-up (`registry` 34.8 s, `prefs` 34.4 s, `csc/open` 32.8 s, `arc/precon/status` 32.5 s): pass 34's item 1. 1 was the ToolKit step loader at 17:28Z (item 5) |

1. **Fixed: Save said "a colleague may be working in it" because of old rows (`2026.12.12.1`, needs a restart).** On Strawbarry at 16:45:47Z, Sylvia saved IED set `s45965a6b13d3` (KCNT1 m2 s2) with `curation.save` "decided 61, total 170, confirmed false". The toast (`curkit.js` `savedWords`) then read "Saved here and uploaded, but the shared database now holds 72 of 245 decided, not 61 — a colleague may be working in it too". Nobody else was in it. `Sync.save_curation_set` (`backend/cloudsync.py`) counted every `curation_events` row under the set id. The cloud holds 245 rows for this set. 170 are the set's events, all as Sylvia left them (61 decided). The other 75 are events that earlier versions of the set had and no copy of the set holds now: 70 rows from 09-25 to 10-09 (ten starts, seven rows each), and 5 from 10-14 that only Strawbarry's and Blackbarry's old shards still list. 11 of those 75 are decided by Shahriar (6 solid, 2 sputter, 1 garbage, 2 flag). Now the read-back is one ordered `select_all` of `event_id,label` for the set (one request per thousand rows, no more than the two `count` calls it replaces for a set under 2,000 events), counted only over the set's own event ids. Run read-only against the cloud on this set, it gives 61 of 170 decided, which matches. A colleague's newer call on one of the set's own events still stops the save reading as confirmed. `tools/check_save_counts_flags.py` gets two cases: the stale rows (2 failures with HEAD's `cloudsync.py`, a pass with the fix, run twice) and the colleague control (passes both ways). Its fake, and the one in `tools/test_curation_tools.py`, now answer `select_all`. `test_curation_tools.py` passes ("all passed"). Nothing in the cloud was changed. **For the user:** the 75 stale rows are still in the cloud's `curation_events` under `s45965a6b13d3__ied`. They no longer upset Save. Whether to delete them, and whether other sets carry rows like them, is yours to decide.
2. **Fixed: a "stuck" note quoted the page's own words as the server's (`2026.12.12.1`, page reload).** At 21:49:51Z on Blackbarry, the Xplorefinder spinner rows read "... with nothing happening behind it; the server last said: The Xplorefinder view has been waiting 32 s for the server, and the server ha...". `lastLiveLine()` in `web/js/solid.js` took the newest non-VACC feed line. In that same scan, `stuck()` had just said three "waiting for the server" lines into the feed. Now it skips the page's own lines (keys `page:` and `page#`, from `BARRY.feed.say`). Only solid.js says those: its stuck, Stopped and Back lines. A new section in `web/_dev/solid.html` feeds a server line, then a page warning, then a spinner 40 s old (the frame's `Date.now` is stood in for two synchronous scans). It gives 79 passed and 2 failed with HEAD's `solid.js`, and 81 of 81 with the fix (run twice). `node --check` is clean. This only changes the wording of the record. It does not change when stuck rows are filed.
3. **Blackbarry's 12-10 "1,717 of 1,717 decided" was the old code, not a failed fix.** That session ran `3257d72f`, whose newest CHANGELOG entry is `2026.11.30.1`. Pass 45's `b29a6acb` is not in it. The cloud holds 330 likely-garbage and 145 likely-spike flags in that pool (`s5998495eac8b__pooled.eb2c7aae2765b`: 616 spike, 427 garbage, 199 flag). Blackbarry's `machines` row has said `2026.12.10.1+b2cd49c6` since 12-11 19:32Z, and Strawbarry's 12-11 save shows the fixed count. So the next save of this pool should read "1,242 of 1,717 decided, 475 of Prospector's flags still to look at".
4. **`7d93b3e2` (Doppler backlog banking) did what it says.** Bluebarry banked 16 Doppler runs 45 s after its 11:30 start (14 KCNT1 Urethane, 1 DEWEY, 1 PTEN). Blackbarry's copies of the same 16 entries arrived with the same entry ids (stamped 19:23Z, after its own restart), so they are one entry seen from two machines, not two entries. That matters because a set made twice doubles. The 16 `@desktop-4h65ai7-d565` bank files are untracked here. The change has no CHANGELOG entry: Bluebarry's report says `2026.12.11.1`, but that entry is another session's uncommitted weekly-report entry in this tree. Strawbarry's and Blackbarry's builds say `2026.12.10.1`.
5. **Open (lead): `/api/vacc/knows` took 38.9 s on Strawbarry, then the ToolKit step loader sat 40 s.** Daphne had turned VACC Mode on at 16:27Z. At 17:26:51Z the feed said "Working out which recordings the VACC can read — matching 2052 recordings to what the VACC holds", and that took 38.9 s. The route's docstring puts the arithmetic at 0.05 s for 687 recordings. The step it said last comes after `REG.all()`, so the time went into `_vacc_staged(wait=False)`, `vaccmod.resolve_many`, `vaccmod.status()` or `drive_map()` (`net use`). Then, after `profile.save` at 17:27:30 (Maddie), the step loader showed for 40 s with no request in flight. The last line before it was "Synced: sent 2 changes". The record's detail was cut at 4000 characters, so the rest of what it saw is lost. This was not measured, and it can only be measured on Strawbarry. No code changed.
6. **Pass 43's item 1 is settled.** Only one Jarvis listens on Bluebarry now: 8733, pid 44972, started 12-11 11:30:52 on `2481aea3`. The old 8733 (pid 17456) and 8734 (pid 21628) are gone. `last_push` moved from 2026-11-30T18:16Z to 2026-12-11T16:44:48Z, and Bluebarry's `machines.last_seen` is 12-11 16:42Z. The push carried pass 45's 270 harness rows from 12-10 into the cloud's `activity`, as real rows. They are not faults. The cloud loop then paused for idleness, as it should.

Builds: Bluebarry `2026.12.10.1+2481aea3` (the report reads the uncommitted `2026.12.11.1` entry). Blackbarry `2026.12.10.1 b2cd49c6` since 12-11. Strawbarry `2026.12.10.1 2481aea3`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`. The fixes are `2026.12.12.1`. Until a machine restarts on it, a save with old rows under its set still says "a colleague may be working in it". Until a page reloads, a spinner note can still quote the page's own words. That is the old code.

Next pass: Bluebarry's 12-12 report. Blackbarry's 12-11 and Strawbarry's reports when git brings them. Then `git fetch`, then the cloud from `2026-12-11T19:59Z` (on `updated_at`; the newest row this pass read). Open items: item 5 (with pass 34's item 1 and pass 38's item 1), item 1's stale rows (the user's call), pass 40's item 2, pass 33's items 1 and 2, and pass 29's list.

## Pass 46: 2026-12-11 (morning, scheduled), 12-10 08:50 to 12-11 08:50

Covered: Bluebarry's 12-10 report (0 faults, 270 actions, build `2026.11.30.1 c91a2b02`; the 270 are about all pass 45's item 3 harness rows) and, from `origin/master` (`3257d72f`, Shahriar, 12-10 16:20), Blackbarry's 12-07 (0 faults, 311 actions, Angelina) and 12-08 (0 faults, 0 actions), both build `2026.11.30.1 2be22a86`. No new error shard. Local HEAD is `b29a6acb` (maliajaff, 12-10 10:50), which commits pass 45's fix `2026.12.10.1`; it is not on `origin/master` yet, so `git diff HEAD origin/master` shows the fix as removed there. That is an unpushed commit, not a revert. No code changed this pass; no harness was run; the cloud was not read.

Still open: 8733 (pid 17456) and 8734 (pid 21628) both still listen on Bluebarry (pass 43's item 1). Next pass: Bluebarry's 12-11 report, Blackbarry's 12-09 and 12-10 when git brings them, whether `b29a6acb` reaches origin, then the cloud from `2026-12-09T19:16Z`. Open items as in pass 45.

## Pass 45: 2026-12-10 (morning, scheduled), 12-09 08:50 to 12-10 08:50

Covered: Bluebarry's 12-09 report (0 faults, 285 actions, build `2026.11.30.1 c91a2b02`, person Maddie Massad; no 12-09 error shard) and its activity shard. HEAD moved to `c91a2b02` (maliajaff, 12-09 12:24, a pull and merge done on Bluebarry, not by this pass). It merges `2be22a86` (Shahriar on Blackbarry, 12-09 10:07: curation, prefs and session files only), and `0fca1097` commits Bluebarry's 12-04 to 12-08 reports, passes 40 to 43 of this file, and the `s8c91e617fdee` curation file that pass 43 found unsynced. `git fetch` left `origin/master` at `c91a2b02`. No app code came, and no shard. Blackbarry's stamps still stop at 12-06, so its 12-07 and 12-09 reports have not come. The cloud, read only, from `2026-12-07T19:06Z` (on `updated_at`): 0 `errors` rows; 306 `activity` rows, all Blackbarry 12-09 15:08Z to 16:08Z (git user Maddie Massad, curating `s5998495eac8b` as Angelina); 507 `curation_reviews` rows on three sets. One fix (item 1).

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-09 | Bluebarry (Maddie Massad) | 0 | 285 actions. Curated `s8c91e617fdee` (saved 1,051 of 1,051, banked v2) and `sded57ceaa9ab` (saved 986 of 993). 6 "stuck" rows: 5 at the 12:26 start-up (`registry` 44.5 s, `toolkit/scopes`, `toolkit/bad-channels`, `curation`, the step loader), pass 34's item 1; 1 `session/state` 35.0 s at 14:16 while curating, pass 38's item 1 |
| 12-09 | Blackbarry (cloud only) | 0 `errors` rows | 3 "stuck" rows at start-up (`csc/open` 32.6 s, `registry` 34.7 s twice), pass 34's item 1. Its report has not come |

1. **Fixed: Save counted Prospector's flags as decided (`2026.12.10.1`, needs a restart).** On Blackbarry on 12-09 the `s5998495eac8b` pool (KCNT1 m577 s1) opened with `curation.open` "left 1043" (846 likely-garbage and 197 likely-spike flags, from HEAD's copy), and the curator saved after an hour with "decided 1717, total 1717, confirmed". Angelina's 12-07 save of the same pool said the same. The Save toast (`curkit.js` `savedWords`) therefore read "Saved. 1,717 of 1,717 decided ... Safe to leave". `curation.progress` and Panning's bar have kept the flags with the work left since 11-05, but `Sync.save_curation_set` (`backend/cloudsync.py`) counted every label except "unspecified", locally and in the cloud count. Now both counts leave out the AI labels (`curation.AI_LABELS` plus the set's own `ai` vocabulary), so `confirmed` still compares like with like. The response carries `ai_flags`, and the toast adds ", 1,043 of Prospector's flags still to look at". No label or set is changed. `tools/check_save_counts_flags.py` saves a 10-event set against a fake PostgREST: 3 failures with HEAD's `cloudsync.py`, a pass with the fix. Two new checks in `web/_dev/curkit.html` for the wording: 60 passed and 2 failed with HEAD's `curkit.js`, and 62 of 62 with the fix (run twice). `node --check` is clean. The `panning.enter` "left 0" beside `curation.open` "left 1043" is not a fault: Panning's `left()` is the bare undecided count, and its bar shows the flags separately.
2. **Pass 43's item 1 is partly settled, by Save rather than by sync.** The 8734 copy was restarted at 12-09 12:24:56 (pid 21628, after the merge), but 8733 (pid 17456, 11-30 10:54) is still listening, and Bluebarry's `last_push` is still 2026-11-30T18:16Z. Its `machines.last_seen` is still 11-30 18:13Z. The Save button sends one set directly, so Maddie's 12-09 saves did reach the cloud. In `s8c91e617fdee`, measured on the review dates in the three copies (Bluebarry at `0fca1097`, Blackbarry at `2be22a86`, Bluebarry now) and the cloud's `curation_events`: 104 events had 12-04 calls on Bluebarry and 81 had 12-07 calls on Blackbarry. Pass 43 counted 97 and 24 against a different base. 31 events have both. The cloud and Bluebarry's copy hold the 12-07 label on 30. On the 31st (`e5a1d475e3b`: garbage 12-04, flag 12-07), they hold garbage, which Maddie chose again on 12-09 at 12:31. All 73 Bluebarry-only 12-04 calls and all 50 Blackbarry-only 12-07 calls are in the cloud as made. So nothing from 12-04 was lost. The 12 events where her 12-04 and 12-07 calls differ now hold the 12-07 call: e08d38c7b1c, e419f607a5f, e49f656c4d4, e50655f7700, e59acd54ca0, e7fad13286e, e8da6b7e27a, e9c23cc93c9, ec186fa4cb1, ec2325f9c52, ec5f688a3ef, edc4c856aaa. Everything else on Bluebarry since 11-30 (activity, bank, sessions) has still not been pushed. **For the user:** end the 8733 server (pid 17456) and start Jarvis once, as before. This pass did not stop it.
3. **This pass's own harness rows.** The three `curkit` runs (port 8791, same `GUI_logs`) wrote about 270 rows into Bluebarry's 12-10 activity shard (`bank.add`/`bank.delete` ×18, `curation.from_bank`/`curation.delete` ×18, and so on, 08:53 to 09:10), under Maddie Massad and with no `test` flag. They also moved stamps in `GUI_logs/sessions/m002_s001_2022-03-18_15-22-43@desktop-4h65ai7-d565.json` (only `_at`, `_shard` and `seen`). The throwaway entries were deleted by the harness. Bluebarry's 12-10 action count will include them. They are not a fault.

Builds: Bluebarry `2026.11.30.1` (the 8734 copy `c91a2b02`, the 8733 copy `a926bfda`). Blackbarry `2026.11.30.1 8e2acc63` or later. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`. The fix is `2026.12.10.1`; until a machine restarts on it, a save still says "N of N decided" with flags in it, and that is the old code.

Next pass: Bluebarry's 12-10 report (with item 3's harness rows in its count), and whether 8733 has gone and `last_push` has moved. Then Blackbarry's 12-07 and 12-09 when git brings them, and the other machines'. Then `git fetch`, then the cloud from `2026-12-09T19:16Z` (on `updated_at`). Open items: item 2 (pass 43's item 1), pass 38's item 1, pass 40's item 2, pass 34's item 1, pass 33's items 1 and 2, and pass 29's list.

## Pass 44: 2026-12-09 (morning, scheduled), 12-08 08:50 to 12-09 08:50

Nothing new. Bluebarry's 12-08 report has 0 faults and 0 actions (build `2026.11.30.1 026e5ee3`, person Maddie Massad), and there is no 12-08 shard. HEAD is still `026e5ee3`, with passes 40 to 43 left uncommitted in this file. `git fetch` left `origin/master` at `6b8d3b7a`, which pass 43 read, so Blackbarry's 12-07 report has not come. The cloud, read only, from `2026-12-07T19:06Z` (on `updated_at`) had 0 `errors` rows and 0 `activity` rows. The newest `machines.last_seen` is still Blackbarry's 12-07 19:05Z. Pass 43's item 1 still holds: 8733 (pid 17456) and 8734 (pid 38276) are both still listening, and Bluebarry's `last_push` is still 2026-11-30T18:16Z. **For the user:** end both servers and start Jarvis once, as pass 43's item 1 says. This pass did not stop either one. No code changed.

Next pass: Bluebarry's 12-09 report and whether Bluebarry has pushed. If it has, check that `s8c91e617fdee`'s 24 repeated events hold the 12-07 label in the cloud. Then Blackbarry's 12-07 and the other machines' reports when git brings them. Then `git fetch`, then the cloud from `2026-12-07T19:06Z`. Open items are unchanged (pass 43's items 1 and 2, pass 40's item 2, pass 34's item 1, pass 33's items 1 and 2, pass 29's list).

## Pass 43: 2026-12-08 (morning, scheduled), 12-07 08:50 to 12-08 08:50

Covered: Bluebarry's 12-07 report (0 faults, 0 actions, build `2026.11.30.1 026e5ee3`, person Maddie Massad; no 12-07 shard). `git fetch` moved `origin/master` to `6b8d3b7a` (Shahriar on Blackbarry, 12-07 10:18 and 13:32). It brings Blackbarry's 12-02, 12-03, 12-04 and 12-06 reports and stamps, its two curation files, prefs and session files, and a `Lab Figures/_PTEN POSTER/RootCanal_3D_Rotation_120126/` folder. It brings no shard and no app code. HEAD is still `026e5ee3`, with passes 40 to 42 left uncommitted in this file. The cloud, read only, from `2026-12-04T20:15Z` (on `updated_at`) had 0 `errors` rows and 310 `activity` rows, all Blackbarry 12-07 (15:23Z to 19:05Z): Angelina 216, Maddie 94. Pass 40's item 1 still holds, and it has now cost work (item 1). No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-02 | Blackbarry (`lcom549913-e62b`, Maddie Massad) | 0 | 683 actions. Build `2026.11.30.1 1bcab530`, written 12-04 13:47 (backfill). Its 46 "stuck" rows were read from the cloud in pass 38 |
| 12-03 | Blackbarry | 0 | 0 actions (backfill, 12-04 13:47) |
| 12-04 | Blackbarry (Angelina Woychosky) | 0 | 355 actions. Build `2026.11.30.1 8e2acc63`, written 12-07 10:24. Its 21 "stuck" rows were read in pass 40 |
| 12-06 | Blackbarry | 0 | 0 actions (backfill, 12-07 10:24). No 12-05 stamp, so Jarvis did not run there that day |
| 12-07 | Bluebarry | 0 | 0 actions |
| 12-07 | Blackbarry (cloud only) | 0 `errors` rows | 21 "stuck" rows (2). Its report has not come yet |

1. **Bluebarry's unsynced curation was partly done again on Blackbarry (pass 40's item 1, open, now costing work).** Bluebarry's `last_push` is still 2026-11-30T18:16Z. 8733 (pid 17456, started 11-30 10:54) and 8734 (pid 38276, started 12-04 14:46) are both still listening. On 12-04 Maddie labeled 97 events on Bluebarry in `s8c91e617fdee` (pooled `e408455888555`): 50 spike, 36 garbage, 11 flag, compared with Blackbarry's copy at HEAD. These are in the untracked `GUI_logs/curation/s8c91e617fdee__poolede408455888555@desktop-4h65ai7-d565.json`. They never reached the cloud or git. So on 12-07 at 18:38Z Blackbarry opened the set with 247 left. Maddie made 81 calls there (cloud `curation_reviews`, 18:40Z to 19:05Z) and saved it "confirmed" at 19:05Z. **24 of those 81 repeat events she had already labeled on 12-04.** She gave the same label 15 times and a different one 9 times: flag→garbage 4, garbage→flag 2, flag→spike 2, spike→flag 1. 73 of the 12-04 calls are on Bluebarry only, and 57 of the 12-07 calls are on Blackbarry only. Nothing is lost yet. When Bluebarry pushes, its 73 extra calls should go up. On the 24 repeated events, the later 12-07 call should win under the merge's time rule, but this pass did not check that. The fix is still the design choice that pass 40 set out, so the code is left alone. **For the user, more urgently now:** close both Jarvis windows on Bluebarry, end both servers (8733 and 8734), and start Jarvis once so it pushes everything since 11-30. Then look at the 9 events where Maddie's two calls differ. Until Bluebarry syncs, the same thing can happen again to any set worked on there. This pass did not stop either process.
2. **"Stuck" rows, Blackbarry, 12-07.** These are the same two patterns as before. 13 rows came in two start-up clusters, at 15:24Z (Angelina, Toolkit: `registry`, `csc/open`, `curation`, `toolkit/scopes`, `toolkit/bad-channels`, the step loader, 30.5 to 35.0 s) and at 18:37Z (the same, plus `device`). These are pass 34's item 1. 8 rows came while Angelina curated `s5998495eac8b` (pooled `eb2c7aae2765b`, saved "confirmed" 1,717 of 1,717 at 15:42Z and 16:54Z): `session/state` 3 times, the step loader, and at 16:54Z `csc/window`, `.../label`, `link` and `.../save` together at 30 to 34.5 s. This is pass 38's item 1. The slowest feed lines were milder than on 12-04: "Reading the curation sets" 22.1 s, "Putting together what changed" 14.1 s, "Working on this recording" 14.0 s, "Checking which records have reached the shared database" 13.7 s (10 lines), "Working on syncstate" 11.3 s. This is still not measured.

Builds: Bluebarry `2026.11.30.1` (the 8734 copy `026e5ee3`, the 8733 copy `a926bfda`). Blackbarry `2026.11.30.1 8e2acc63`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 12-08 report, and whether Bluebarry has pushed (`last_push` in `GUI_logs/.cache/cloud_state.json`). If it has, check that `s8c91e617fdee`'s 24 repeated events hold the 12-07 label in the cloud. Then Blackbarry's 12-07, and the other machines' reports when git brings them. Then `git fetch`, then the cloud from `2026-12-07T19:06Z` (on `updated_at`). Open items: item 1 (pass 40's item 1), item 2 (pass 38's item 1), pass 40's item 2, pass 34's item 1, pass 33's items 1 and 2, and pass 29's list.

## Pass 42: 2026-12-07 (morning, scheduled), 12-06 08:50 to 12-07 08:50

Nothing new. Bluebarry's 12-06 report has 0 faults and 0 actions (build `2026.11.30.1 026e5ee3`, person Maddie Massad), and there is no 12-06 shard. HEAD is still `026e5ee3`, with passes 40 and 41 left uncommitted in this file. `git fetch` left `origin/master` at `1bcab530`, so no other machine's report came. The cloud, read only, from `2026-12-04T20:15Z` (on `updated_at`) had 0 `errors` rows and 0 `activity` rows. The newest `machines.last_seen` is still Blackbarry's 12-04 20:10Z. Pass 40's item 1 still holds: 8733 (pid 17456) and 8734 (pid 38276) are both still listening, and Bluebarry's `last_push` is still 2026-11-30T18:16Z, a week now. This pass did not stop either one. No code changed.

Next pass: Bluebarry's 12-07 report and whether Bluebarry has pushed again. Then Blackbarry's 12-02 and 12-04 and the other machines' reports when git brings them. Then `git fetch`, then the cloud from `2026-12-04T20:15Z`. Open items are unchanged (pass 40's items 1 and 2, pass 34's item 1, pass 33's items 1 and 2, pass 29's list).

## Pass 41: 2026-12-06 (morning, scheduled), 12-05 08:50 to 12-06 08:50

Nothing new. Bluebarry's 12-05 report has 0 faults and 0 actions (build `2026.11.30.1 026e5ee3`, person Maddie Massad), and there is no 12-05 shard. HEAD is still `026e5ee3`, with pass 40 left uncommitted in this file. `git fetch` left `origin/master` at `1bcab530`, so no other machine's report came. The cloud, read only, from `2026-12-04T20:15Z` (on `updated_at`) had 0 `errors` rows and 0 `activity` rows. Pass 40's item 1 still holds: both servers are still listening (8733 pid 17456, 8734 pid 38276), Bluebarry's `last_push` is still 2026-11-30T18:16Z, and its `machines` row still says `last_seen` 11-30 18:13Z. This pass did not stop either one. No code changed.

Next pass: Bluebarry's 12-06 report and whether Bluebarry has pushed again. Then Blackbarry's 12-02 and 12-04 and the other machines' reports when git brings them. Then `git fetch`, then the cloud from `2026-12-04T20:15Z`. Open items are unchanged (pass 40's items 1 and 2, pass 34's item 1, pass 33's items 1 and 2, pass 29's list).

## Pass 40: 2026-12-05 (morning, scheduled), 12-04 08:50 to 12-05 08:50

Covered: Bluebarry's 12-04 report (0 faults, 121 actions, build `2026.11.30.1 026e5ee3`, person Maddie Massad; no 12-04 error shard). HEAD is now `026e5ee3` (maliajaff, 12-04 14:44). It merges `1bcab530` (Shahriar on Blackbarry, 12-04 13:13), which brings only Blackbarry's curation, prefs and session files and no report, shard or app code. Passes 37 to 39 are committed in it. `git fetch` left `origin/master` at `1bcab530`, so HEAD is one commit (`4f02c420`) ahead and nothing new is waiting. Blackbarry's stamps still stop at 12-01, so its 12-02 and 12-04 reports have not come. The cloud, read only, from `2026-12-02T22:17Z` (on `updated_at`) had 0 `errors` rows and 354 `activity` rows, all Blackbarry 12-04 (18:44Z to 20:14Z). It had **none from Bluebarry**, and that led to item 1. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 12-04 | Bluebarry (Maddie Massad) | 0 | 121 actions. 2 "stuck" rows at start-up (`/api/registry` 33 s, `/api/prefs` 32 s): pass 34's item 1. Its activity never reached the cloud (1) |
| 12-04 | Blackbarry (cloud only) | 0 `errors` rows | 21 "stuck" rows: 4 from Maddie at start-up in Sessions (`registry` 34.5 s, `csc/open` 32.5 s, twice; pass 34's item 1), 17 from Angelina curating `s5998495eac8b` (pooled `eb2c7aae2765b`, 1,717 of 1,717 decided, saved 20:14Z). Same bursts as pass 38's item 1 (2) |

1. **Bluebarry has not synced since 11-30, because an idle Jarvis holds the sync lock (new, open, a design choice).** Bluebarry's `GUI_logs/.cache/cloud_state.json` has `last_push` 2026-11-30T18:16Z and was last written then. The cloud's `machines` row for it has `last_seen` 11-30 18:13Z. None of the 121 actions from 12-04 are in `activity`, and no `shard_files` row exists for Maddie's 12-04 curation (`s8c91e617fdee`, pooled `e408455888555`, 1,051 of 1,051 decided, "confirmed" save at 16:46 local). Two servers are running from this folder now. One is on **8733**, pid 17456, started **11-30 10:54** on `a926bfda` and still alive. The other is on **8734**, pid 38276, started 12-04 14:46. The 12-04 activity lines show the 8734 one (`panning.js` served from `127.0.0.1:8734`). Here is the cause, in `backend/app.py`. `_cloud_loop` lets only the process holding `.cache/cloud_loop.lock` sync, and the other one `return`s for good ("another Jarvis on this computer is syncing"). The holder pauses after `IDLE_AFTER` (600 s) with no human input, and it wakes only on clicks to **its own** server (`_last_human`, `cloud_idle`). A record written by the other server sets only that server's `_push_wanted`/`_push_urgent` flags. So while someone works in the 8734 copy, the 8733 copy stays paused and nothing goes up. Nothing is lost: the work is on disk and will go up on the next push from whichever copy syncs. The fix is a choice. (a) A second "Activate Jarvis" could open the running server instead of starting one on the next port (`start.py` `free_port`/`PORT_TAKEN`). (b) The lock could follow use: an idle holder drops it and a busy copy takes it, with a loser that keeps retrying instead of returning. (c) The holder's idle test could count writes or activity from the shared `GUI_logs`. Each changes how sync behaves, so the code is left alone. **For the user now:** close both Jarvis windows and end both servers (8733 and 8734), then start Jarvis once. The new one takes the lock and pushes everything since 11-30 18:16Z. That includes Maddie's curation set and the Bluebarry profile now naming Maddie Massad. This pass did not stop either process. The 8733 copy is also why the 12-01 to 12-03 reports say `a926bfda`. It is also worth checking whether other lab machines run a forgotten first copy. The two start-up stalls on 12-04 came while both servers were up.
2. **Curation stalls, Blackbarry, 12-04.** This is pass 38's item 1 again. Across the 21 rows, the slowest feed lines are "Checking which records have reached the shared database" (`/api/cloud/items`, up to 56.6 s, 30 lines) and "Working on this recording" (up to 55.9 s, 28). After those come "Reading the people list" (14.0 s), "Working on syncstate" (10.7 s), "Reading a stretch of the recording" (9.2 s) and "Drawing a panel" (9.0 s). Still not measured. Pass 38's suggestion stands: time `/api/cloud/items` and `Store.upsert_session` on Blackbarry while someone curates.

Builds: Bluebarry `2026.11.30.1`. The 8734 copy runs `026e5ee3` and the 8733 copy `a926bfda`. Blackbarry is on `2026.11.30.1`. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 12-05 report, and whether Bluebarry has pushed again (`last_push` in `GUI_logs/.cache/cloud_state.json`; `activity` rows with `machine=Bluebarry`). Then Blackbarry's 12-02 and 12-04, and Rain's, Homebarry's, Isabella's, Daphne's, Samara's and Strawbarry's when git brings them. Then `git fetch`, then the cloud from `2026-12-04T20:15Z` (on `updated_at`). Open: item 1 (new), item 2 (pass 38's item 1, pass 24's lead), pass 34's item 1, pass 33's items 1 and 2, and pass 29's list.

## Pass 39: 2026-12-04 (morning, scheduled), 12-03 08:50 to 12-04 08:50

Nothing new. Bluebarry's 12-03 report has 0 faults and 0 actions (build `2026.11.30.1 a926bfda`), and there is no 12-03 shard. HEAD is still `220bad11`, with passes 37 and 38 left uncommitted in this file. `git fetch` left `origin/master` at `ae0c3e17`, which pass 38 read. The cloud, read only, from `2026-12-02T13:50Z` (on `updated_at`) had 0 `errors` rows and 681 `activity` rows, all Blackbarry 12-02 rows that pass 38 read (the last at 22:16Z). Nothing came after that. No code changed.

Next pass: Bluebarry's 12-04 report, then the same list as pass 38 (Blackbarry's 12-02 and later; Rain's 11-27 has still not come; 12-04 was the last day its backfill could write it, so after that it will not come unless Rain ran Jarvis by then). Then `git fetch`, then the cloud from `2026-12-02T22:17Z`. Open items are unchanged.

## Pass 38: 2026-12-03 (morning, scheduled), 12-02 08:50 to 12-03 08:50

Covered: Bluebarry's 12-02 report (0 faults, 0 actions, build `2026.11.30.1 a926bfda`; no 12-02 shard). HEAD is still `220bad11`, and pass 37's section was left uncommitted in this file. `git fetch` moved `origin/master` to `ae0c3e17` (Shahriar on Blackbarry, 12-02 09:35 and 15:33). It brings Blackbarry's 11-25 and 12-01 reports and stamps, plus curation, event-bank, prefs and session files. The rest is `Lab Figures/` work. It brings no shard and no app code. Blackbarry's 11-25 report was written on 12-01 at 16:30 by `2026.11.30.1 4a4aa86f`. That is pass 35's backfill fix at work on a second machine: the 11-25 stamp was missing until then. The cloud, read only, from `2026-12-01T13:50Z` (on `updated_at`) had 0 `errors` rows and 1,102 `activity` rows, all from Blackbarry. 421 were the 12-01 rows that pass 37 read. 681 are new, from 12-02: Angelina to 20:40Z, then Maddie Massad 20:41Z to 22:16Z. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-25 | Blackbarry (`lcom549913-e62b`, Angelina Woychosky) | 0 | 151 actions. Build `2026.11.30.1 4a4aa86f`, written 12-01 16:30 (backfill) |
| 12-01 | Blackbarry | 0 | 422 actions. Build `2026.11.30.1 abd7e377`, written 12-02 09:41. Its 16 "stuck" rows were read in pass 37 |
| 12-02 | Bluebarry | 0 | 0 actions |
| 12-02 | Blackbarry (cloud only) | 0 `errors` rows | 46 "stuck" rows (1). No report yet |

1. **"Stuck" rows, Blackbarry, 12-02, now on `2026.11.30.1`.** There are 46 rows: 21 from Angelina (`sd8526842fb00`, pooled `e43d7cc18bbde`) and 25 from Maddie (`s8c91e617fdee`, pooled `e408455888555`) in 95 minutes. Two start-up clusters (14:41Z in Toolkit and 20:39Z to 20:40Z in Sessions and Toolkit: `registry`, `csc/open`, `toolkit/scopes`, `toolkit/bad-channels`, `device`, `curation`, 30 to 35 s) are pass 34's item 1. The rest came in Xplorefinder curation. They arrive in bursts of 4 to 6 rows, about 15 minutes apart. In each burst `session/state`, `csc/window`, `link` (POST), `.../label` and the spinners all hit 30 to 33 s together. The cadence comes from the reporter (`web/js/solid.js` `once()` files each thing at most once per 10 minutes, after 30 s). It does not point to a timer, and the stall is probably close to continuous while someone curates. Across all 62 stuck rows since 12-01, the feed lines inside them show the slow work. "Working on syncstate" took up to 53.3 s (21 lines). "Working on a curation set" took up to 47.3 s (38). "Checking which records have reached the shared database" (`/api/cloud/items`) took up to 45.5 s (49). "Working on this recording" took up to 26.1 s (32). Reading and drawing stayed at 1 to 4 s. `SyncState.answer` (`backend/syncstate.py`) takes only its own lock. So it would take something shared, the store's `_LOCK` (pass 24) or the GIL, to make unrelated curation routes wait together. This is pass 24's lead, firmer now, and it is still not measured. Timing `/api/syncstate`, `/api/cloud/items` and `Store.upsert_session` on Blackbarry while someone curates would settle it. Blackbarry has the most curation and bank files of any machine.

Builds: Bluebarry `2026.11.30.1` (HEAD `220bad11`). Blackbarry is now on `2026.11.30.1` (`abd7e377`). Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 12-03 report. Then Blackbarry's 12-02 and later, Rain's 11-27 (due at Rain's first start on `2026.11.30.1` or later, if that is by 12-04) and 11-30 and later, Homebarry's 11-28 and later, Isabella's Mac 11-24 and later, Daphne's 11-27 and later, and Samara's and Strawbarry's when git brings them. Then `git fetch`, then the cloud from `2026-12-02T13:50Z` (on `updated_at`). Open: item 1 above (pass 24's lead), pass 34's item 1, pass 33's items 1 and 2, and pass 29's list. Apart from item 1, all are unchanged.

## Pass 37: 2026-12-02 (morning, scheduled), 12-01 08:50 to 12-02 08:50

Covered: Bluebarry's 12-01 report (0 faults, 0 actions, build `2026.11.30.1 a926bfda`; no 12-01 shard). HEAD is now `220bad11` (maliajaff, 12-01 13:51). Since pass 36's `e35da15b` it brings only Bluebarry's 11-30 report, stamps and TRIAGE.md, with no app code. `git fetch` moved `origin/master` to `4a4aa86f` (Shahriar on Blackbarry, 12-01 11:08 to 13:54). It brings Blackbarry's 11-24 and 11-30 reports and stamps, plus its curation, event-bank, prefs and session files. The rest is `Lab Figures/` work (`PTEN_Manuscript2_handoff`, `_KCNT1 POSTER/code/finalizing_v1`). It brings no shard and no app code. The cloud, read only, from `2026-11-30T13:50Z` (filtered on `updated_at`; the `errors` table has no `created_at`) had 0 `errors` rows and 429 `activity` rows: 8 from Bluebarry (11-30) and 421 from Blackbarry (12-01 16:34Z to 22:38Z). No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-24 | Blackbarry (`lcom549913-e62b`, now Angelina Woychosky) | 0 | 258 actions. Build `2026.11.24.1 39d9e0cf`, written 11-25 11:31 |
| 11-30 | Blackbarry | 0 | 0 actions. Build `2026.11.24.1 bf278623`, written 12-01 11:16 |
| 12-01 | Bluebarry | 0 | 0 actions |
| 12-01 | Blackbarry (cloud only) | 0 `errors` rows | 16 "stuck" rows (1). No report yet |

1. **"Stuck" rows, Blackbarry, 12-01.** Two came at start-up in Sessions (21:29Z: `GET /api/registry` 34.7 s and `POST /api/csc/open` 32.7 s, right after "Ready"). This is pass 34's item 1. The other fourteen came in Xplorefinder between 21:39Z and 22:38Z, while Angelina curated the VACC recording `sd8526842fb00` (pooled set `e43d7cc18bbde`, 2,641 decided, saved at 22:38Z) in 0.8 s windows. They hit `session/state`, `csc/window`, `link`, `curation/.../label` and `.../save`, and a spinner, at 30 to 35 s each. Each sat beside "Checking which records have reached the shared database" (up to 15.7 s) or "Working on syncstate" (up to 15.4 s). This is pass 24's lead again, now on a fourth machine. It is still not measured, and Blackbarry runs `2026.11.24.1`.

Builds: Bluebarry `2026.11.30.1` (HEAD `220bad11`). Blackbarry's tree has not merged since `2026.11.24.1`: `bf278623`'s CHANGELOG still tops out there. Rain `2026.11.28.2`, Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 12-02 report. Then Blackbarry's 12-01 and later, Rain's 11-27 (due at Rain's first start on `2026.11.30.1` or later, if that is by 12-04) and 11-30 and later, Homebarry's 11-28 and later, Isabella's Mac 11-24 and later, Daphne's 11-27 and later, and Samara's and Strawbarry's when git brings them. Then `git fetch`, then the cloud from `2026-12-01T13:50Z` (on `updated_at`). Open: pass 34's item 1, pass 33's items 1 and 2, and pass 29's list. All are unchanged.

## Pass 36: 2026-12-01 (morning, scheduled), 11-30 08:50 to 12-01 08:50

Covered: Bluebarry's 11-30 report (0 faults, 8 actions, build `2026.11.30.1 a926bfda`, so the backfill fix was running; no 11-29 or 11-30 shard). HEAD is now `e35da15b`, which commits pass 35's `2026.11.30.1` and brought Rain's 11-28 and 11-29 reports (read in pass 35). `git fetch` moved `origin/master` to `c37bf375` (Rain and TheShanri, 11-30 to 16:15). It brings only `Lab Figures/` poster work, with no report, stamp, shard or app code. Rain's stamps on origin still end at 11-29 and lack 11-27, so Rain has not yet started a build with the backfill fix. The cloud was not read. No code changed.

Next pass: Bluebarry's 12-01 report. Then Rain's 11-27 (due at Rain's first start on `2026.11.30.1` or later, if that is by 12-04) and 11-30 and later, Homebarry's 11-28 and later, Isabella's (Mac and Blackbarry) 11-24 and later, Daphne's 11-27 and later, and Samara's and Strawbarry's when git brings them. Then `git fetch`, then the cloud from `2026-11-30T13:50Z`. Open: pass 34's item 1, pass 33's items 1 and 2, and pass 29's list. All are unchanged.

## Pass 35: 2026-11-30 (morning, scheduled), 11-29 08:50 to 11-30 08:50

Covered: HEAD is still `a926bfda`. Pass 34's section was left uncommitted in this file. `git fetch` moved `origin/master` to `82f4dd3b` (TheShanri and SkylerDY, 11-28 21:52 to 11-29 22:11). It brings Rain's 11-28 and 11-29 reports and stamps. The rest is lab figures (`KCNT1_DS_10Mice_IED_112826`), Seahorse and Sextant work (`2026.11.28.2`), `backend/er2/`, and Homebarry's Root Canal and bank files. No error shard came by git or sync. Bluebarry wrote no 11-29 report and has no 11-29 shard: Jarvis did not run here that day. The cloud, read only, from `2026-11-29T13:50Z` had 0 `errors` rows and 1 `activity` row (Rainberry `link.scope`, 00:16Z). One fix (`2026.11.30.1`).

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-27 | Rainberry (Rain) | 1 (pass 33) | **Never reported.** Rain's stamps go from 11-26 to 11-28. **Fixed** (1) |
| 11-28 | Rainberry | 0 | 0 actions. Build `2026.11.28.2 4998bf50`, written 11-29 19:18 |
| 11-29 | Rainberry | 0 | 0 actions. Same build and write time |

1. **A day Jarvis was closed at six, followed by a day it never ran, got no report.** `_dayreport_tick` (`backend/app.py`) looked only at yesterday and today. Rain's Jarvis took the `braces/profile` fault on 11-27 at 14:00 local and was closed before 18:00. It stayed closed on 11-28, and next started on 11-29 at about 19:16. That start wrote 11-28 (yesterday) and 11-29 (today), but never 11-27. `dayreport.due`'s docstring already promises "an earlier day's whenever it is out of date (the computer was off at six...)". Only the tick fell short of that. Fix (`2026.11.30.1`, needs a restart): new `_dayreport_days` adds any day of the week before yesterday (`DAYREPORT_BACKFILL_DAYS = 7`) that has this computer's own error or activity file. The usual `due` stamp test then decides each day. A day with no records still gets no report. New `tools/check_dayreport_backfill.py`: with the old day list put back, 2 of its 8 checks FAIL (the missed day has no report). With the fix, all 8 pass. `tools/check_dayreport_race.py` and `tools/test_dayreport.py` still pass. Rain's 11-27 report will be written at Rain's first start after pulling, if that is by 12-04.

Builds: Bluebarry `2026.11.28.1` (HEAD `a926bfda`). Rain is now on `2026.11.28.2 4998bf50`, the second machine with the day-report race fix. Homebarry `2026.11.27.1`, Daphne `2026.11.19.3`.

Next pass: Bluebarry's 11-30 report. Then Rain's 11-27 (written by the fix once pulled) and 11-30 and later, Homebarry's 11-28 and later, Isabella's (Mac and Blackbarry) 11-24 and later, Daphne's 11-27 and later, and Samara's and Strawbarry's when git brings them. Then `git fetch`, then the cloud from `2026-11-30T13:50Z`. Open: pass 34's item 1 (start-up "stuck" rows), pass 33's items 1 (tool servers run the report loop) and 2 (Braces' first half-second), and pass 29's list. All are unchanged.

## Pass 34: 2026-11-29 (morning, scheduled), 11-28 08:50 to 11-29 08:50

Covered: HEAD is now `a926bfda` (maliajaff, 11-28 21:35). It commits pass 33's `2026.11.28.1` (the day-report race fix and `tools/check_dayreport_race.py`). `git fetch` left `origin/master` at HEAD, and the working tree is clean. HEAD's merges brought Bluebarry's 11-27 and 11-28 reports, Rain's 11-24 and 11-26, Homebarry's 11-24 to 11-27 (read in pass 33), and the **first report from Daphne Lyons's Mac** (`daphnes-air.home-2078`, 11-26). No new error shard came. The cloud, read only, from `2026-11-28T13:50Z` had 0 `errors` rows. It had 12 `activity` rows, all from Bluebarry, and the last was at 18:14Z. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-26 | Daphne's Mac (`daphnes-air.home-2078`) | 0 | 0 actions. Build `2026.11.19.3 d81597fc`, ten days behind. No cloud row from it since at least 11-24 |
| 11-27 | Bluebarry (Shahriar) | 0 | 7 actions. Build `2026.11.28.1 3ea03a06`, so the report was written by the race fix. No shard |
| 11-28 | Bluebarry | 0 | 20 actions, same build. No shard. 3 "stuck" rows at 18:01Z (1) |

1. **"Stuck" rows at start-up.** These were in the Seahorse view at 13:01 local: `GET /api/registry` 34.5 s, `POST /api/prefs` 34.2 s and `POST /api/csc/open` 32.5 s. They came 3 to 5 s after "Ready". All three waited while "Reading the recording list: merging every computer's records" ran. This is the same shape as Rain's start-ups in passes 27 and 29, and pass 24's lead. It is still not measured.

Builds: Bluebarry runs `2026.11.28.1` (HEAD `a926bfda`), Rain `2026.11.24.1 c472756a`, Homebarry `2026.11.27.1 63701799`, Daphne `2026.11.19.3`. No `dayreport.write` fault has come since the fix, but only Bluebarry runs it.

Next pass: Bluebarry's 11-29 report. Then Rain's 11-27 and later, Homebarry's 11-28 and later, Isabella's (Mac and Blackbarry) 11-24 and later, Daphne's 11-27 and later, and Samara's and Strawbarry's when git brings them. Then `git fetch`, then the cloud from `2026-11-29T13:50Z`. Open: pass 33's items 1 (tool servers run the report loop) and 2 (Braces' first half-second), and pass 29's list. All are unchanged.

## Pass 33: 2026-11-28 (morning, scheduled), 11-27 08:50 to 11-28 08:50

Covered: HEAD is now `3ea03a06` (maliajaff, 11-27 16:13). Its merges brought
Rainberry's 11-24 and 11-26 reports. `git fetch` moved `origin/master` to
`a14c5d75` (TheShanri and SkylerDY, 11-27 to 21:47). It brings the first
reports by git from **Homebarry** (`home-14fe`, Shahriar at home), 11-24 to
11-27, plus Seahorse film tools, `backend/er2/engine.py` and
`backend/extraction.py`. Two error shards came by sync and are on disk:
`2026-11-25@Isabellas-MacBook-Air.local.jsonl` and
`2026-11-27@Rainberry.jsonl`. The cloud, read only, from `2026-11-24T13:50Z`
(passes 30 to 32 skipped it): 6 `errors` rows, the same six faults below
and no others. 3,100 `activity` rows: Isabella's Mac 1,438, Rainberry 880,
Blackbarry 408, Homebarry 290, Bluebarry 69, DESKTOP-NR2H5O7 15. 225 of them
are `client.error` ("stuck") rows. Floss was not read. One fix
(`2026.11.28.1`) and one open item.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-24 | Rainberry (Rain) | 0 | 782 actions. Build `2026.11.24.1 c14179ef` |
| 11-24 to 11-26 | Homebarry (`home-14fe`) | 0 | 0, 1 and 95 actions. Build `2026.11.24.1 058efc16` |
| 11-24, 11-25 | Blackbarry (Isabella) | 0 `errors` rows | 257 and 151 actions in the cloud. No report by git since 11-23 |
| 11-25 | Isabella's Mac | 4, 1 distinct | `braces/profile` "None of those channels could be read here.", set `bre1fa5fb2eb`, 22:15:55Z to 22:24:03Z. No report by git; shard and cloud. **Open** (2) |
| 11-25 | DESKTOP-NR2H5O7 (Avery) | 0 `errors` rows | 15 actions in the cloud |
| 11-26 | Rainberry | 0 | 0 actions. Build `2026.11.24.1 c472756a` |
| 11-27 | Homebarry | 1 | `dayreport.write` "[WinError 2] ... `stamps@home-14fe.json.tmp` -> ..." at 18:00:12. Build `2026.11.27.1 63701799`. **Fixed** (1) |
| 11-27 | Rainberry | 1 | The same `braces/profile` line, 19:00:10Z, same set. No report by git yet. **Open** (2) |
| 11-27 | Bluebarry (Shahriar) | 0 | 7 actions, 15:18 to 16:16; no shard. No report yet: the server stopped before 18:00, so its first tick today writes it |
| 11-24 to 11-28 | all | 0 | 225 "stuck" rows. Slow, not faults (3) |

1. **Two writers of the day report raced on one scratch file.**
   `_dayreport_write` (`backend/app.py`) wrote the report and
   `stamps@<shard>.json` through a fixed `<file>.tmp`. When two writers run
   at once, the first renames the scratch file, and the second's rename
   finds it gone. That is the exact message. Nothing serialized writers. A
   second Jarvis on the same computer (start.py takes the next port), the
   Errors view's "write it now", and **any process that imports
   `backend.app`** each start their own `barry-dayreport` loop, 90 s after
   import. On Homebarry, three Seahorse pages started at 17:59:30, :32 and
   :34 local. Each page shows its own "Indexing the analysis scripts" run,
   with different start times and lengths (23.5, 24.3 and 25.7 s), so three
   servers indexed separately. Origin's new film tools
   (`tools/seahorse/film/render_film.py`, through `tools/ui_shots.py`
   `serve`) start a private server in their own process, without
   `BARRY_HARNESS_SERVER`. Three started together at about 17:58:40 would
   all tick at about 18:00:10, the first tick to find 11-27 due. That is
   the likely trio. Fix (`2026.11.28.1`, needs a restart):
   `_dayreport_put` writes through a scratch name of each writer's own
   (pid and a random tag, like `shards._write_json`). It also retries the
   rename that Windows refuses while another process has the target open.
   Both writers write the same day, so the last rename wins and nothing is
   lost. New `tools/check_dayreport_race.py`:
   - Part 1 runs a second writer to completion between the first one
     writing its stamps and renaming them.
   - Part 2 makes Windows refuse one rename.
   - On the old code, 5 checks FAIL, one with the exact Homebarry message.
     With the fix, all 10 pass. `tools/test_dayreport.py` still passes.

   **The user's call:** should tools that run a private server set
   `BARRY_HARNESS_SERVER`, or something narrower? These are
   `tools/ui_shots.py`, the film tools that use it, and the lab scripts
   that `from backend.app import app` (Beyond Lock Steps,
   KCNT1_DS_Prelim). Today they run the report loop and the other
   background loops. Their pages' activity and stalls are also logged as
   the machine's real activity. Homebarry's cloud rows are almost all
   headless pages: 107 `link.scope` with nothing else done, and 140 of its
   142 "stuck" rows in the Seahorse view, 11-26 to 11-28.
2. **Braces cannot draw, or search, the first half-second of a
   recording.** All five `braces/profile` faults came seconds after set
   `bre1fa5fb2eb` (KCNT1 m1604 s2, a VACC session) was opened. Braces
   opens on row 0, which is stamped at 0.261 s. The viewer's curve asks for
   `was ± window` (0.061 to 0.461 s). `profile_window` reads from
   `max(0, t0 - PAD_S)` = 0. Then `span_csd` (`backend/braces.py:866`) sets
   the wanted part to that clamped start `+ PAD_S`, which is 0.5 s. That
   leaves 0.5 to 0.461 s, which is nothing. So `span_csd` returns None, and
   the cluster's copy says "None of those channels could be read here." The
   channels were read; the window is in the first half-second. Row 1
   (0.290 s) fails the same way. The bench card's wider window still draws,
   but starts at 0.5 s. **The aligning pass has the same trim**
   (`find_peaks` keeps only `lo:hi`, `braces.py:1103`, and `event_template`
   at :954). So candidates before 0.5 s are never considered. In this set,
   rows 0 and 1 are the set's only two `no_peak` rows. Row `i`=3 moved
   0.450 → 0.523 s (+73 ms, not flagged) into the first allowed stretch.
   Across the 190 sets on disk, 17 stamps lie within 0.5 s plus reach of
   a start. Seven were pushed just past 0.5 s: PTEN m5 s2 0.429 → 0.518
   (three sets) and → 0.569 (one), m56 s8 0.338 → 0.533, m59 s11
   0.352 → 0.549, and the m1604 row above. All but the m1604 row are
   flagged ("near the edge" or "unlike the others"). This has been so since
   `6bb57fc1` (11-03).
   Left alone, because each fix changes what Braces measures near a start,
   which is the user's decision. Options:
   - (a) Use the caller's own start when the padding was clamped. The
     first 0.5 s is then filtered with no margin, and the Butterworth's edge
     ringing could become a "peak".
   - (b) Keep the first half-second out, but say so: "Braces needs half a
     second of recording before a window to filter it". Do not file that
     as a fault (pass 25's question on handled refusals).
   - (c) As (b), and flag those stamps "near the edge" instead of moving
     them to the first sample after 0.5 s.

   For VACC sessions the cluster runs its own copy of `braces.py`, so any
   fix there arrives when that copy is updated.
3. **"Stuck" rows.**
   - Homebarry: 140 in the Seahorse view, all headless film or screenshot
     pages (item 1). Not a person waiting.
   - Rainberry: 18 in Xplorefinder on 11-27. One was "waiting 33 s ...
     Working in Braces" at 19:01:53Z, just before the 274-call commit of
     `bre1fa5fb2eb`. Also 10 in the ToolKit on 11-24.
   - Blackbarry 16, Bluebarry 14, DESKTOP-NR2H5O7 10, Isabella's Mac 8.

   Not measured; pass 24's lead stands.

Builds: Bluebarry has HEAD `3ea03a06`. On disk it also has the other
session's uncommitted Sextant and Seahorse work (`tools/sextant/run.py`,
`web/js/seahorse*.js`, `web/seahorse.css`, `web/seahorse/sextant/*`), which
this pass did not touch. It also has this pass's `2026.11.28.1`
(`backend/app.py`: `_dayreport_put` and the two calls to it in
`_dayreport_write`; `CHANGELOG.md`; `tools/check_dayreport_race.py`). Rain
runs `2026.11.24.1 c472756a`, Homebarry `2026.11.27.1 63701799`. Isabella's
Mac on 11-25 is unknown, since no report came. The braces fault is in code
from 11-03, so every build has it.

Next pass: Bluebarry's 11-27 and 11-28 reports. Then Rain's 11-27,
Homebarry's 11-28, and Isabella's (Mac and Blackbarry) 11-24 and later.
Then Samara's and Strawbarry's when git brings them. Then `git fetch`, then
the cloud from `2026-11-28T13:50Z`. A `dayreport.write` "[WinError 2]" on a
build at or after `2026.11.28.1` would mean the fix failed. Before that build
it is the old code. `braces/profile` "None of those channels could be read
here." will recur whenever a set whose first stamp is before about 0.3 s is
opened, until item 2 is decided. Open: items 1 (tool servers) and 2
(Braces' first half-second) above; pass 29's list, unchanged.

## Pass 32: 2026-11-27 (morning, scheduled), 11-26 08:50 to 11-27 08:50

Covered: Bluebarry's 11-26 report (0 faults, 0 actions, build `2026.11.24.1 b4fe3377`; no 11-26 shard). `git fetch` left `origin/master` at `058efc16`, so no other machine's report or shard arrived; HEAD is still `21774364`. The cloud was not read. No code changed.

Next pass: Bluebarry's 11-27 report; Rain's, Isabella's (Mac and Blackbarry) and Samara's 11-24 and later; Strawbarry's 11-20 and later when git brings them; the cloud from `2026-11-24T13:50Z`. Every open item from pass 29 stands unchanged.

## Pass 31: 2026-11-26 (morning, scheduled), 11-25 08:50 to 11-26 08:50

Covered: Bluebarry's 11-25 report (0 faults, 16 actions, build `2026.11.24.1 b4fe3377`; no 11-24 or 11-25 shard) and, by HEAD's merges (HEAD `21774364`), Isabella's Mac 11-24 report (0 faults, 858 actions, build `2026.11.24.1 5fdc7ced`). `git fetch` moved `origin/master` to `058efc16`; it brings PTEN manuscript handoff code under `Barry Playground/` but no report, shard or app code. The cloud was not read. No code changed.

Next pass: Bluebarry's 11-26 report; Rain's, Isabella's (Mac and Blackbarry) and Samara's 11-24 and later; Strawbarry's 11-20 and later when git brings them; the cloud from `2026-11-24T13:50Z`. Every open item from pass 29 stands unchanged.

## Pass 30: 2026-11-25 (morning, scheduled), 11-24 08:50 to 11-25 08:50

Covered: Bluebarry's 11-24 report (0 faults, 48 actions, build `2026.11.24.1 8528bd44`; no 11-24 shard). HEAD is `1fc9aa72`; its merges brought Blackbarry's (`lcom549913-e62b`, Isabella) 11-19 to 11-23 reports: 0 faults, 0/6/0/0/521 actions, builds `2026.11.18.2` then `2026.11.23.1`. `git fetch` moved `origin/master` to `6ecec712`; it brings curation, event-bank, prefs and session files but no report, shard or app code. The cloud was not read this pass. No code changed.

Next pass: Bluebarry's 11-25 report; Rain's, Isabella's (Mac and Blackbarry) and Samara's 11-24 and later; Strawbarry's 11-20 and later when git brings them; the cloud from `2026-11-24T13:50Z`. Every open item from pass 29 stands unchanged.

## Pass 29: 2026-11-24 (morning, scheduled), 11-23 08:50 to 11-24 08:50

Covered: Bluebarry's 11-23 report and shard (14 rows, all `test: true`).
HEAD is now `4a5c9e3b` (maliajaff, 11-23 11:53). It commits pass 28's
`2026.11.23.1` in `9c140d9d`. `git fetch` moved `origin/master` to `b1fd83fd`
(12 commits). The fetch brought Rain's and Isabella's 11-23 reports and the
first reports from Samara Sahagian's machine, `samarasahagia-839d` (11-17,
11-22 and 11-23). No error shard came by git. The two
`*@Isabellas-MacBook-Air.local.jsonl` shards on disk hold only the 11-22
lines that pass 28 read. The cloud, read only, from `2026-11-23T13:50Z`:
14 `errors` rows, all Bluebarry's test rows below. There are 1,830
`activity` rows (Isabella's Mac 1,234, Rainberry 561, Bluebarry 32,
Blackbarry 3) and 16 `client.error` rows, all "stuck". Floss: Rain's
`20261109-102332-eca9` is still the only open ticket. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-17, 11-22 | Samara's machine (`samarasahagia-839d`) | 0 | 0 actions. Build `2026.11.16.1 3f39ab7c` |
| 11-23 | Bluebarry (Shahriar) | 0 (14 test) | `ui/mode.bounce` from `_dev/panfold.html` and `_dev/panmany.html`, 11:17:09 to 11:17:55. A harness run by the other session |
| 11-23 | Rainberry (Rain) | 0 | 755 actions. Build `2026.11.23.1 b3f71e8d` |
| 11-23 | Isabella's Mac (`-c6a7`) | 0 | 957 actions. Build `2026.11.23.1 6e659496`. Pass 28's fix holds (1) |
| 11-23 | Samara's machine | 0 | 18 actions. Build `2026.11.16.1` (3) |
| 11-23 | Blackbarry (Isabella, Aggie Krempasky) | 0 `errors` rows | 3 actions in the cloud (`link.scope`, `profile.who`). No report |
| 11-23 to 11-24 | Rainberry, Isabella's Mac | 0 | 16 "stuck" rows. Slow, not faults (2) |

1. **Pass 28's fix is holding on the Mac that showed the fault.** Isabella
   merged `2026.11.23.1` at 14:03 local (`a5a08827`, 20:03Z). She then
   started Jarvis four times (`link.scope` at 20:05Z, 00:06Z, 00:11Z and
   02:37Z). No `cloud.sync` row came from the Mac after that. On 11-22 she
   had one at every start. Four starts on one day is a small sample, so keep
   watching. Since the fix, a first request that fails is no longer written
   down. Pass 28's question about logging why it fails is still the user's.
2. **"Stuck" rows**, in seven clusters:
   - Rainberry start-ups, 14:26Z (ToolKit) and 03:37Z (Sessions):
     `GET /api/registry` 30 to 35 s, with `prefs`, `toolkit/scopes`,
     `toolkit/bad-channels` and `curation` beside it. All of them waited
     while "Reading the recording list: gathering figures, decks and
     banked events / merging every computer's records" ran. Pass 27's
     17:09Z cluster had the same shape.
   - Rainberry Xplorefinder: 14:57Z (`curation/<set>/pooled` 31.6 s),
     03:50Z (`csc/window`, `cfc/job` ×2 and `session/state`, 32 to 33 s)
     and 04:09Z (`csc/window` 34.5 s). Each came beside a run of "Checking
     which records have reached the shared database" (5.7 to 7.4 s each),
     "Working on syncstate: done in 13.5 s" or "Reading the curation sets:
     done in 22.3 s", and syncs that sent 3 to 14 changes.
   - Isabella's Mac Xplorefinder: 20:07Z (`csc/window` 30.3 s; "Reading a
     stretch of the recording: done in 19.1 s" and "Putting together what
     changed: done in 37.6 s", next to a sync of 6 changes). Then 20:22Z
     (two spinners at 30 s, beside eight sync checks of 3.2 to 4.6 s and a
     sync of 39 changes).
   This is pass 24's lead again, and now it shows on a Mac too. It is still
   not measured.
3. **Samara's machine has never sent anything to the cloud.** The
   `activity` table has no row for a machine like `samara`, at any time,
   but her 11-23 report counts 18 actions. Her faults would reach a pass
   only by git. She is a week behind (`2026.11.16.1`). This is not a fault
   in the code. Whether her machine should be signed in to the shared
   database is the user's call.

Builds: Bluebarry's report says `2026.11.21.1 38ec1337`. The server that
wrote it started before `2026.11.23.1` was written, so Bluebarry does not
run that fix yet. Rain and Isabella run `2026.11.23.1`, Samara `2026.11.16.1`. The
only uncommitted code in the app is `tools/ui_shots.py`, which is someone
else's work. `origin/master` adds no app code. Besides `GUI_logs` it brings
`.DS_Store` and the executable bit on `_Jarvis/Activate Jarvis.command` and
`_Jarvis/Setup Mac.command` (Isabella, `722d136c`).

Next pass: Bluebarry's 11-24 report and shard. Rain's, Isabella's and
Samara's 11-24 reports. Strawbarry's 11-20 and later, and Blackbarry's
11-13/11-14/11-18 and later, when git brings them. Then `git fetch`, then
the cloud from `2026-11-24T13:50Z`. A start-up `cloud.sync` "not answering"
line on a build at or after `2026.11.23.1` still means two real failures
in a row. Watch for `er2/run/refresh` on a build at or after
`2026.11.21.1`. Open, unchanged: pass 22's item 1, pass 18's two watches,
the `session/state` and Xplorefinder stalls beside a sync check (pass 24's
lead, now on the Mac too), Rain's Floss ticket, pass 23's NS_ERROR_ABORT
watch, pass 25's question on handled refusals in the Errors view, and pass
28's question on logging why the first request after a start fails. New:
item 3, Samara's machine and the cloud.

## Pass 28: 2026-11-23 (morning, scheduled), 11-22 08:50 to 11-23 08:50

Covered: Bluebarry's 11-22 report (0 faults, 0 actions; there is no 11-22
shard). HEAD is still `d1ab8e63`. `git fetch` moved `origin/master` to
`84c622be` (14 commits since `e235e270`). Git brought Rain's 11-21 and 11-22
reports and the first reports from Isabella Piatek's MacBook Air, under two
shards: `isabellas-macbook-air.lo-56af` (11-18, 11-19) and `-c6a7` (11-21,
11-22). No error shard came by git. The cloud, read only, from
`2026-11-22T13:50Z`: 5 `errors` rows (all Isabella's Mac, the fault below),
1,777 `activity` rows (Rainberry 1,197, Isabella's Mac 580) and 6
`client.error` rows, all "stuck". Floss: Rain's `20261109-102332-eca9` is
still the only open ticket.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-18 | Isabella's Mac (`-56af`) | 0 | 0 actions. Build `2026.11.19.2 2d84737b` |
| 11-19 | Isabella's Mac (`-56af`) | 1 | `cloud.sync` "not answering (no connection)" 17:06:51, 8 s after start. **Fixed** (1) |
| 11-21 | Isabella's Mac (`-c6a7`), Rainberry | 0 | 0 and 1,165 actions |
| 11-22 | Isabella's Mac (`-c6a7`) | 5, 1 distinct | The same `cloud.sync` line, 12:52:56 to 19:05:35 (local, UTC-6), each 9 to 10 s after a start. Build `2026.11.20.1 ab879f2d`. **Fixed** (1) |
| 11-22 | Rainberry (Rain), Bluebarry | 0 | 950 and 0 actions. Rain on `2026.11.20.1 e235e270` |
| 11-22 | Rainberry | 0 | 6 "stuck" rows. Slow, not faults (2) |

1. **A sync that was never sent was filed as a fault.** Each of the six
   lines on Isabella's Mac came 8 to 10 s after a start (`link.scope` or
   `welcome.open` from boot; the welcome's sync step then said "skipped"),
   and each one's hold had 9 to 11 s left. The hold was 15 s, so a request
   had failed about 5 s earlier and `cloud._went_away` was holding every
   call (`backend/cloud.py`, `_AWAY`). The sync that followed was not sent:
   `_call` raised `CloudAway` without a request. `_cloud_sync_once`
   (`backend/app.py` ~34240) logs a dropped connection only "if the next
   attempt fails too". It read the held sync as that next attempt (after a
   lone "cannot reach", `log_next` was set), or, when another call (the
   presence beat or the welcome) had made the request that failed, logged
   the held sync at once, because a `CloudAway` message is not in its
   "transient" list. The Mac reached the database the rest of the time:
   580 of its actions and these five rows are in the cloud. The exception is
   13:13:36, whose hold had 58 s left, which means three failures in a row:
   a real gap, and it would still be logged. Fix (`2026.11.23.1`, needs a
   restart): `CloudAway` carries `failures`, the run of failed requests
   behind the hold. A held sync with fewer than two is treated as transient
   and does not use up `log_next`, which waits for a sync that is sent. Two
   failures in a row behind a hold are still logged. `tools/check_syncitems.py`
   part 3 has four new checks. Two FAIL on the old sync logic (with the
   `cloud.py` half in) and all pass with the fix. **Still open:** why the
   Mac's first request after a start fails. The `cannot reach ...: <reason>`
   text is kept only in `_cloud_last["error"]` and is never written down, so
   nothing here says whether it is DNS, TLS or the network not being up yet.
   It does no harm (the next sync goes through), but if it should be
   understood, the reason has to be logged once. That is the user's call.
2. **"Stuck" rows**, all Rainberry Xplorefinder: 16:12Z
   (`GET /api/curation/<set>/pooled...` 34 s) and five at 23:22Z
   (`POST /api/session/state` 30.5 s, and loading 30 to 35 s). Both times,
   "Checking which records have reached the shared database" ran beside
   them for 12.4 s and 20.1 s, next to a sync ("sent 14 changes"). Pass
   24's lead again; still not measured.

Builds: Bluebarry has HEAD `d1ab8e63` plus, uncommitted, the other
session's `2026.11.21.2` and this pass's `2026.11.23.1` (`backend/cloud.py`
CloudAway; `backend/app.py`, one hunk in `_cloud_sync_once`, separate from
the other session's hunks; `tools/check_syncitems.py`). Rain runs
`e235e270` (`2026.11.20.1`). Isabella's Mac runs `ab879f2d`
(`2026.11.20.1`).

Next pass: Bluebarry's 11-23 report and shard; Rain's and Isabella's 11-23;
Strawbarry's 11-20 and later and Blackbarry's 11-13/11-14/11-18 and later
when git brings them; then `git fetch`, then the cloud from
`2026-11-23T13:50Z`. A start-up `cloud.sync` "not answering" line on a build
at or after `2026.11.23.1` means two real failures in a row, not this
fault. Watch for `er2/run/refresh` on a build at or after `2026.11.21.1`.
Open, unchanged: pass 22's item 1, pass 18's two watches, the
`session/state` and Xplorefinder stalls beside a sync check (pass 24's
lead), Rain's Floss ticket, pass 23's NS_ERROR_ABORT watch, pass 25's
question on handled refusals in the Errors view. New: item 1's question on
logging why the first request after a start fails.

## Pass 27: 2026-11-22 (morning, scheduled), 11-21 08:50 to 11-22 08:50

Covered: Bluebarry's 11-21 report and shard (4 rows, all `test: true`),
Rain's 11-20 and 11-21 reports. HEAD is now `d1ab8e63` (maliajaff, 11-21
15:43), which committed pass 26's `2026.11.21.1` fix and
`tools/check_er2_fetch_race.py`. `git fetch` moved `origin/master` to
`e235e270` (SkylerDY, 11-21 20:49: curation files and Rain's 11-21 report,
no code). No other machine's shard came by git. The cloud, read only, from
`2026-11-21T13:50Z`: 0 `errors` rows, 1,629 `activity` rows (Rainberry
1,619, Bluebarry 10), 14 `client.error` rows, all "stuck". Floss: Rain's
`20261109-102332-eca9` is still the only open ticket. No code changed.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-20 | Rainberry (Rain) | 0 | 0 actions, build `2026.11.20.1 38ec1337` |
| 11-21 | Rainberry (Rain) | 0 | 1,165 actions, build `2026.11.20.1 5a48a7d0` (before `2026.11.21.1`) |
| 11-21 | Bluebarry (Shahriar) | 0 (4 test) | `panel:bandpower` 0.05 Hz refusal, `ui/mode.bounce` cfc, `dspca/fit` ×2 (class count, CSD box): the other session's harness probes |
| 11-21 to 11-22 | Rainberry, Bluebarry | 0 | 14 "stuck" rows. Slow, not faults (1) |

1. **"Stuck" rows.** Rainberry 17:09Z (Seahorse, `registry` and `prefs`
   34 s, start-up), 19:57Z (Xplorefinder: `session/state` 30.5 s,
   `csc/window` and `panel` 31.8 s), 11-22 00:57Z (ToolKit step loader
   35 s); Bluebarry 20:43Z to 21:26Z (Seahorse `registry` 34 s three
   times, `csc/open` 32 s, longtasks of 1 to 2 s). Rainberry's 19:57Z
   stall is pass 24's lead again: its lines show "Checking which records
   have reached the shared database" started twice (`req:0498-3060`,
   `req:4fca-4476`) and unfinished, beside "Working on this recording",
   after two syncs (17 changes, then 1) while Rain was stepping through
   one-second windows. Same shape as Avery's and Strawbarry's 11-20 rows.
   Still not measured: it needs a timing run on a machine with a cloud
   backlog, which an unattended pass on Bluebarry cannot reproduce.

Builds: Bluebarry has HEAD `d1ab8e63` (`2026.11.21.1` committed;
`2026.11.21.2`, the other session's Project Evolve work, uncommitted on
disk). Rain runs `5a48a7d0` (`2026.11.20.1`), before the er2 fix.

Next pass: Bluebarry's 11-22 report and shard; Rain's 11-22; Strawbarry's
11-20 and later and Blackbarry's 11-13/11-14/11-18 and later when git
brings them; then `git fetch`, then the cloud from `2026-11-22T13:50Z`.
Watch for `er2/run/refresh` on a build at or after `2026.11.21.1`. Open,
unchanged: pass 22's item 1, pass 18's two watches, the `session/state` and
Xplorefinder stalls beside a sync check (pass 24's lead, seen again above),
Rain's Floss ticket, pass 23's NS_ERROR_ABORT watch, pass 25's question on
handled refusals in the Errors view.

## Pass 26: 2026-11-21 (morning, scheduled), 11-20 08:50 to 11-21 08:50

Covered: Bluebarry's 11-19 report (written 11-20 09:21; its 3 pool
refusals are the ones pass 25 read from the shard) and 11-20 report and
shard (1 real fault, 22 `test: true`). HEAD is now `38ec1337` (the 11-20
merges, 05e38e79..38ec1337: `2026.11.20.1`, Seahorse and the rest, no
error-path change). `git fetch` moved `origin/master` to `5a48a7d0`
(SkylerDY, 11-21 01:55), which brought only Rain's 11-20 report. The 11-20
merges brought 27 more reports, every one 0 faults: Jeremy's MacBook
(`jeremy-barrys-macbook-pr-caa1`) 11-01 to 11-19, all on
`2026.10.30.3 9cb1c3f7`, 13 actions on 11-02 and none since; Strawbarry
(`barrylab-d8e8`) 11-18 (447 actions) and 11-19 (0), build
`2026.11.16.1 c2c85848`; `ip0af58640` 11-18 (0, `2026.11.18.2 c32ca305`);
Avery's DESKTOP-NR2H5O7 11-19 (0, `2026.11.19.3 d81597fc`); Aggie's Mac
11-19 on both addresses (`ip0af5d200` 133 actions, `mac.lan` 0). One new
shard: DESKTOP-NR2H5O7's 11-20 (2 `cloud.sync` rows). The cloud, read only,
from `2026-11-19T13:50Z`: 24 `errors` rows (all in the shards below or
already read by pass 25), 1,405 `activity` rows, 60 `client.error` rows, all
"stuck". Floss: Rain's `20261109-102332-eca9` is still the only open ticket.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-01 to 11-19 | Jeremy's MacBook | 0 | Old build `2026.10.30.3`, barely used |
| 11-18, 11-19 | Strawbarry, `ip0af58640`, DESKTOP-NR2H5O7, Aggie's Mac | 0 | |
| 11-19 | Bluebarry (Shahriar) | 0 (3 refusals) | Pass 25 item 1, the designed read-first path |
| 11-20 | Bluebarry (Shahriar) | 1 | `er2/run/refresh` WinError 32 on `r005\results\146.json.part`, 09:21:58. **Fixed** (1) |
| 11-20 | Bluebarry | 22 test | `ui/mode.bounce` ×20 (12:09 to 17:56) and `doppler/estimate` CSC9000 ×2: the other session's harness runs |
| 11-20 | DESKTOP-NR2H5O7 (Avery Sullenberger) | 0 | `cloud.sync` "Remote end closed connection" 16:02Z and HTTP 520 16:11Z: Supabase not answering, Jarvis backed off as designed (as 11-05). Not a fault (2) |
| 11-20 | Rainberry (Rain, `desktop-ah45fae-e173`) | 0 | 0 actions. Build `2026.11.20.1 38ec1337`. The machine now calls itself Rainberry |
| 11-19 to 11-21 | all | 0 | 27 new "stuck" rows. Slow, not faults (2) |

1. **Extraction Room 2.0 refresh collided with itself.** The run folder
   shows it: `r005\results\2.json` to `259.json` were written one every
   ~0.5 s from 09:20:29 to 09:23:34, with a 14 s gap after `137.json`, and
   `146.json` landed at 09:21:58.48, just after the fault. So two
   `POST /api/er2/run/r005/refresh` requests were running: "Ask the VACC and
   bring answers home" (`web/js/extraction_er2.js` ~171) has no busy state,
   a fetch takes three minutes (one ssh `cat` per task), and a second press
   started a fetch from the same unanswered list. Both wrote each answer
   through the same `<i>.json.part` (`er2run._write_json`), and one renamed
   the other's open `.part`. The second fetch finished the job, so nothing
   was lost. Same class as the 10-30 `joeexport` race. Fix
   (`2026.11.21.1`, needs a restart): `er2run.fetch_vacc` takes a per-run
   lock, so a second press waits and then brings home only what is
   missing, and `_write_json` writes through a per-thread `.part`.
   `tools/check_er2_fetch_race.py` (four fetches of a throwaway run in a
   temp folder, fake VACC runner): 3 FAIL with WinError 32 on the code as
   it was, 12 ok with the fix. `backend/er2run.py` also holds the other
   session's uncommitted 11-20 work (`TASK_MEM`, `tasks=`, `partition`,
   the typed leaderboard groups); my two hunks are separate from theirs
   (`_write_json` and `fetch_vacc`/`_FETCHING` only). A busy state on the
   button would be nicer still; I left the page alone.
2. **"Stuck" rows, the new ones.** Avery on DESKTOP-NR2H5O7, 11-20 15:52Z
   to 16:28Z: a start-up cluster (`registry`, `prefs`), then Xplorefinder
   waits of 31 to 35 s ("working out which recording it is", "a curation
   set", and four where the server said nothing) in the same minutes as
   the Supabase 520 above. Strawbarry 17:49Z and 18:58Z (Xplorefinder, 31
   to 45 s, the second beside "Checking which records have reached the
   shared database"), Blackbarry 18:24Z (start-up), Bluebarry 21:39Z
   (ToolKit reading a stretch, 32 s), Rainberry 11-21 06:48Z (start-up).
   Slow, not faults. Avery's and Strawbarry's 18:58Z rows fit pass 24's
   lead (a sync check running beside the request); still not measured.

Builds: Bluebarry has HEAD `38ec1337` (`2026.11.20.2` uncommitted on disk,
the other session's), plus this pass's `2026.11.21.1`, uncommitted. Rain
runs `38ec1337`. Strawbarry's last report is on `c2c85848`
(`2026.11.16.1`); Jeremy's MacBook is on `2026.10.30.3` and has not pulled
since.

Next pass: Bluebarry's 11-21 report and shard; Strawbarry's 11-20 and
later and Blackbarry's 11-13/11-14/11-18 and later when git brings them;
then `git fetch`, then the cloud from `2026-11-20T13:50Z`. Watch for
`er2/run/refresh` on a build at or after `2026.11.21.1`. Open, unchanged:
pass 22's item 1, pass 18's two watches, the `session/state` and
Xplorefinder stalls beside a sync check (pass 24's lead), Rain's Floss
ticket, pass 23's NS_ERROR_ABORT watch, pass 25's question on handled
refusals in the Errors view.

## Pass 25: 2026-11-20 (morning, scheduled), 11-19 08:50 to 11-20 08:50

Covered: Bluebarry's 11-19 shard (17 rows, 14 of them `test: true`) and
activity. Its 11-19 report has not been written yet (no tick since 18:00).
HEAD is now `05e38e79` (the 11-19 afternoon merges took in `2026.11.18.2`
to `2026.11.19.3`). `git fetch` moved `origin/master` to `a441677a` (Aggie,
11-19 21:24). Git brought six reports, all 0 faults: Daphne Lyons's 11-05
(`ip0af51b5c`), Rain's 11-11 and 11-18 (`desktop-ah45fae`, 0 actions),
Blackbarry's 11-17 (Isabella, 140 actions, build `2026.11.16.1 7b2196df`),
and Aggie's Mac 11-18 and 11-19 (`ip0af5d200`, 133 actions on 11-19, build
`2026.11.19.3 a0fbe323`). No new error shard came by git. The cloud, read
only, from `2026-11-18T13:50Z`: 17 `errors` rows, all Bluebarry's (the shard
below), 954 `activity` rows, 46 `client.error` rows, all "stuck". Floss:
Rain's `20261109-102332-eca9` is still open.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-05 | `ip0af51b5c` (Daphne Lyons) | 0 | 0 actions. Build `2026.11.06.4 83b3c701` |
| 11-11, 11-18 | DESKTOP-AH45FAE (Rain Younger) | 0 | 0 actions. Build `2026.11.18.2 06bd0fde` |
| 11-17 | Blackbarry (Isabella Piatek) | 0 | 140 actions |
| 11-18, 11-19 | `ip0af5d200` (Aggie Krempasky) | 0 | 0 and 133 actions |
| 11-19 | Bluebarry (Shahriar) | 0 (3 refusals, 14 test) | `rootcanal/pool-fit` "N versions of sets have not been read yet" ×3, 12:57:33 to :35. The designed read-first path (1). The 14 test rows are the other session's StrataScope (`ui/mode.bounce`, 12:33 to 15:04) and `dspca/fit` (16:51) probes |
| 11-19 | Bluebarry, DESKTOP-AH45FAE | 0 | 33 new "stuck" rows. Slow, not faults (2) |

1. **Pool refusals on Bluebarry** (12:57:33 to :35, three fits as members
   were changed, 9/18/9 members). `_rootcanal_pool_members`
   (`backend/app.py` ~15296) refuses with `away` naming unread versions, and
   `rootcanal.js` (~8771) reads them by itself and fits again. That is what
   happened: `rootcanal.read` at 12:57:53, 14:33, 14:36 and 15:00, a VACC
   batch of 13 at 14:43, and the pools saved again at 15:04. Not a fault.
   It still lands in the report because `fail()` records every refusal. If
   the user wants handled refusals (ones with `away` that the page resolves
   by itself) kept out of the Errors view, that is their call; I left it.
2. **"Stuck" rows.** Rain on DESKTOP-AH45FAE, 11-19 20:41Z: the usual
   start-up cluster (`registry` 35 s, `prefs`). Bluebarry 16:32 to 16:54
   local: `GET /api/rootcanal/workflows` 31 to 35 s and
   `/api/rootcanal/workflow/<id>` 30 to 35 s, every ~2 min, with a
   `link.scope` each time and "Taking stock of what is saved on this
   computer -- done in 27.7 s" in the lines. That is a fresh page start each
   time, in the minutes the other session was running harnesses (its
   `dspca/fit` test faults and `guides.*` at 16:51). Start-up slowness, as
   in passes 19 to 24, not a fault. Also 11:45 and 12:26 (ToolKit 1.1 s
   freeze; `rootcanal/done` and `candidates` 34 s at a start). The 11-18
   Strawbarry/Blackbarry rows pass 24 already read.

No code changed and there is no CHANGELOG entry.

Builds: Bluebarry has `2026.11.19.3` on disk (HEAD `05e38e79`). Aggie's Mac
ran `2026.11.19.3 a0fbe323` on 11-19, so it has pass 23's `2026.11.18.1`.
Blackbarry ran `7b2196df` (`2026.11.16.1`) on 11-17. A new machine name,
`ip0af58640.int.uvm.edu`, sent 6 actions to the cloud (the `f987` Mac on
another address, by the look of it); it has no report.

Next pass: Bluebarry's 11-19 and 11-20 reports and the 11-20 shard. Then
Strawbarry's 11-18 and later, Blackbarry's 11-13/11-14/11-18 and later when
git brings them. Then `git fetch`, then the cloud from `2026-11-19T13:50Z`.
Open, unchanged: pass 22's item 1 (a DS-PCA bundle opened on a machine
without its read), pass 18's two watches, the Blackbarry `session/state`
stalls (pass 24's lead), Rain's Floss ticket, pass 23's NS_ERROR_ABORT
watch.

## Pass 24: 2026-11-19 (morning, scheduled), 11-18 08:50 to 11-19 08:50

Covered: Bluebarry's 11-18 report (0 faults, 22 actions). There is no
11-18 or 11-19 shard. `git fetch` brought five commits from 11-18: Rain's
`715487f5`/`c2c85848` (09:16), Shahriar's `a71fcafb`/`7b2196df` (12:10)
and Samara Sahagian's `3f39ab7c` (14:29), which merges in her `658cba52`
from 10-30. `origin/master` is `3f39ab7c`, and HEAD is still `a5e56299`.
They change only `GUI_logs`, no code. With them came Strawbarry's 11-17
report and the first shards from a new machine, `samarasahagia-839d`
(profile, people, workbench and one session). It has no report and no
stamps file. Blackbarry's 11-13, 11-14, 11-17 and 11-18 reports and
Strawbarry's 11-18 have not come. The cloud, read only, from
`2026-11-17T13:50Z`: 3 `errors` rows (Bluebarry's three 11-17 test faults,
which pass 23 already read), 996 `activity` rows and 49 `client.error`
rows. All 49 are "stuck", and 36 of them pass 23 had already read. Floss:
Rain's `20261109-102332-eca9` is still open, here and on origin.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-17 | Strawbarry (Aggie Krempasky, Maddie Massad) | 0 | 366 actions. Build `2026.11.16.1 05254eea` |
| 11-18 | Bluebarry (Shahriar) | 0 | 22 actions |
| 11-18 | Strawbarry (Sylvia Clouse, Maddie Massad, Rain Younger, Aggie Krempasky) | 0 `errors` rows | 156 actions in the cloud. No report yet |
| 11-18 | Blackbarry (Isabella Piatek) | 0 `errors` rows | 280 actions in the cloud. No report yet |
| 11-18 | Strawbarry, Blackbarry | 13 new "stuck" rows | Slow, not faults (1) |

1. **"Stuck" rows** (cloud `activity`), the 13 new ones. None is
   `GET /api/link`.
   - Start-up clusters (`registry` ~35 s, `prefs`, `csc/open`,
     `arc/precon/status`, `toolkit/bad-channels`, curation sets):
     Strawbarry at 14:38Z (Rain) and Blackbarry at 17:15Z to 17:16Z.
   - Blackbarry `POST /api/session/state` in Xplorefinder: 42.8 s at
     17:46:35Z, 42.8 s at 18:30:13Z and 31.5 s at 18:44:59Z, with
     `csc/window` 31 to 32 s beside the first and the last. That makes
     eighteen since 11-09. Pass 19's open item, still not measured. One new
     lead from the server lines the rows carry: in all three, a sync chip
     check ("Working on syncstate" and "Checking which records have reached
     the shared database", 3 to 10 s each) and a push ("Synced: sent 2 to
     54 changes") ran in the seconds before. At 18:45:04Z and :06Z two
     `/api/session*` requests finished after 1 min 4 s and 1 min 5 s.
     `Store.upsert_session` holds the store's global `_LOCK` for its whole
     read-modify-write. Inside it, `get_session` (`backend/store.py`
     ~510) first reads the shard named for the gid. Records are filed
     under their key, so with a gid in the identity that read usually
     misses and it falls back to `all_sessions()`. That recompiles every
     session shard whenever any shard has been written, and the pull
     writes them. I have not shown
     that this is what holds the 30 to 60 s. Measuring it needs Blackbarry,
     and it is a design question as well, so I left it open.

No code changed and there is no CHANGELOG entry.

Builds: Bluebarry's 11-18 report says `2026.11.18.2 a5e56299`. That is the
other session's Extraction Room 2.0 and pass 23's `2026.11.18.1`, both
uncommitted here. Strawbarry ran `05254eea` on 11-17, so it now has pass
18's Floss fix (`2026.11.13.1`, "Floss finds git") and Rain's ticket can be
retried there. It does not have `2026.11.18.1`. No NS_ERROR_ABORT
"promise" row has come from it since.

Next pass: Bluebarry's 11-19 report and shard. Then Strawbarry's 11-18 and
Blackbarry's 11-13/11-14/11-17/11-18 reports when git brings them, and any
report from `samarasahagia-839d`. Then `git fetch`, then the cloud from
`2026-11-18T13:50Z`. Open: pass 22's item 1 (a DS-PCA bundle opened on a
machine without its read), pass 18's two watches, the Blackbarry
`session/state` stalls with the lead above, Rain's Floss ticket, and pass
23's NS_ERROR_ABORT watch.

## Pass 23: 2026-11-18 (morning, scheduled), 11-17 08:50 to 11-18 08:50

Covered: Bluebarry's 11-17 report and shard. HEAD has moved to `a5e56299`
(maliajaff's commit `1a6973ac`, 11-17 10:58, took in the uncommitted
`2026.11.11.5` to `2026.11.16.1` work). `git fetch` brought `05254eea`
(Rain, 11-17 13:32) and `bd823077` (Shahriar, 14:47): `origin/master` is
`bd823077`. Git brought Strawbarry's 11-12 to 11-16 reports and
Blackbarry's 11-15 and 11-16. Blackbarry's 11-13/11-14 and both machines'
11-17 have not come. The cloud, read only, from `2026-11-14T13:50Z`: 4
`errors` rows (Blackbarry's 11-16 DS-PCA fault and Bluebarry's three test
faults), 1044 `activity` rows and 60 `client.error` rows, one of them a real
fault. Floss: Rain's `20261109-102332-eca9` is still open, here and on
origin.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-12 to 11-15 | Strawbarry (Eshal Anwer) | 0 | 64, 29, 0, 0 actions. Build `2026.11.11.4 f9792b6e` |
| 11-16 | Strawbarry (Maddie Massad) | 0 in the report, 1 in the cloud | `client.error` "promise", NS_ERROR_ABORT from `window.open` in `popOutPanes`. **Fixed** (1) |
| 11-15 | Blackbarry (Isabella Piatek) | 0 | 0 actions. Build `2026.11.11.4 8c391def` |
| 11-16 | Blackbarry (Isabella Piatek) | 1 | `dspca/fit` "That read is not on this machine any more", 12:54:31. Pass 22's item 1, already read from the shard. Still open |
| 11-17 | Bluebarry (Shahriar) | 0 (3 test) | 33 actions. `extraction/one` "no version 9/10/11" on `980b57eab496` at 16:05:14, all `test: true`: the other session's probes |
| 11-16, 11-17 | all three | 0 `errors` rows | 59 "stuck" rows. Slow, not faults (2) |

1. **Panning on Strawbarry, a pop-up that threw** (11-16 18:09:52Z, Maddie
   Massad, KCNT1 m531 s1, pooled set `s69cf561a98cf`). The page reported an
   unhandled rejection: `[Exception... "Abort" nsresult: "0x80004004
   (NS_ERROR_ABORT)"]` at `xplore.js` line 3678, `popOutPanes`, called from
   `openAids` → `layout` → `enter` in `panning.js`. The stack format and the
   nsresult say Firefox. Line 3678 is the `window.open` for the aid window.
   `popOutPanes` handled a blocked window (`null`) but not a throw, so the
   throw went up through `enter()` right after `setMode('panning')`, before
   `publishMarks`, `goTo`, `render` and `beat`: Panning was left half open.
   The activity shows Panning left at 18:09:28, entered at 18:09:41 to :42,
   the error 10 s later, then the recording opened again at 18:09:57 and
   only window moves after it. Why Firefox refused I cannot tell from here
   (the usual cause is a named window that is still closing, and Panning
   closes `barry-panning-aids` on leave). The fault is that a refusal broke
   the mode. Fixed in `2026.11.18.1`: `popOutPanes` catches the throw, notes
   it in the debug log, says "The browser would not open the second window.
   Leave and re-enter this mode to try again." and returns `null`, as for a
   blocked window. All six callers (Panning, Spotter, Curate, Braces, CFC
   scope, StrataScope) already go on without a window on `null`.
   `web/_dev/popoutthrow.html` (new) stubs the frame's `window.open` to
   throw, return null and work. With the fix taken out: 5 ok, 3 fail. With
   it in: 8 ok. `aidkeys` still 12 ok. A reload is enough. Strawbarry gets
   it when it pulls; it is still on `f9792b6e`.
2. **"Stuck" rows** (cloud `activity`): 59. None is `GET /api/link`.
   - Start-up clusters (`registry` ~35 s, `csc/open`, `prefs`,
     `arc/precon/status`, `toolkit/scopes`, `curation`): Strawbarry 11-16
     15:43Z and 11-17 14:36Z, Blackbarry 11-16 17:19Z and 11-17 19:52Z.
   - Blackbarry `POST /api/session/state`: **62.8 s** at 11-16 18:44:29Z
     (the longest yet) and 34.8 s at 11-17 20:23:56Z, both in Xplorefinder,
     with `csc/open` 32 s twice just before the first. Pass 17's open item,
     now fifteen since 11-09. At 11-16 19:24Z a cluster of eleven (Toolkit
     `session/bad`, `toolkit/scopes`, `rootcanal/meta`, `/done`,
     `/candidates`, `/workflows`, `csc/window` and two spinners), with
     "Working on syncs" beside them. Not measured; left open with pass 19's
     note.
   - Bluebarry 11-17 17:12Z: 25 `GET /api/rootcanal/workflow/<id>` at
     30 s, all at once, plus `rootcanal/done` and `/candidates`: the Root
     Canal page fetching every workflow in parallel. Also 11-16 22:11Z
     `doppler/estimate` 32 s and `doppler/batch/plan` 34 s. Slow, not
     broken; left open.

What changed, all in `2026.11.18.1` and uncommitted:
- `web/js/xplore.js`, `popOutPanes` (around 3674–3701): the `try` around
  `window.open`. That file had no other uncommitted work.
- `web/_dev/popoutthrow.html` (new).
- `CHANGELOG.md`: the `2026.11.18.1` entry.

Builds: Bluebarry's 11-17 report still says `2026.11.13.7 de71a7fc`, though HEAD
was `a5e56299` from 10:58 that day: most likely the server was started
before the commit and not restarted. I did not check. Strawbarry ran `f9792b6e` on
11-12 to 11-16, so it does not have pass 18's Floss fix and Rain's ticket
cannot be retried there yet. Blackbarry ran `8c391def` on 11-15 and 11-16.

Next pass: Bluebarry's 11-18 report and shard. Then Strawbarry's and
Blackbarry's 11-17 reports (365 and 140 actions in the cloud, no `errors`
rows) and Blackbarry's 11-13/11-14 when git brings them. Then `git fetch`,
then the cloud from `2026-11-17T13:50Z`. Open: pass 22's item 1 (a DS-PCA
bundle opened on a machine without its read), pass 18's two watches, the
Blackbarry `session/state` stalls, and Rain's Floss ticket. Watch for
another NS_ERROR_ABORT now that it is caught: it would show only as a
`popOutPanes` line in the debug log and the toast, not as a fault.

## Pass 22: 2026-11-17 (morning, scheduled), 11-16 08:50 to 11-17 08:50

Covered: Bluebarry's 11-16 report (build `2026.11.13.7 de71a7fc`, 0 faults,
3 actions; no Bluebarry 11-16 or 11-17 shard). `git fetch` brought
`8c391def` (Shahriar, 11-16 12:16): `origin/master` is `8c391def`, HEAD
still `de71a7fc`. It carries Blackbarry's 11-12 report and Strawbarry's
11-09 to 11-11 (all 0 faults; Strawbarry on `24e7b82f`, Blackbarry on
`03847324`). Strawbarry's 11-12/11-13 and Blackbarry's 11-13 still have not
come. A Blackbarry 11-16 shard is on disk here (`errors/2026-11-16@Blackbarry.jsonl`)
with one real fault. Cloud not read this pass.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-09 to 11-11 | Strawbarry (Angelina Woychosky) | 0 | Build `2026.11.06.4 24e7b82f` |
| 11-12 | Blackbarry (Isabella Piatek) | 0 | 114 actions, build `03847324` |
| 11-16 | Bluebarry (Shahriar) | 0 | 3 actions |
| 11-16 | Blackbarry (Isabella Piatek) | 1 | `dspca/fit` "That read is not on this machine any more" (1). Open |

1. **DS-PCA fit on a read this machine never made** (17:54:31Z, gid
   `sc74c98b2495d`, read `75398bb10d0c`). `dspca.load_read` refuses
   because the `.npz` is absent. The read cache is machine-local, but an
   X-ray bundle (an artifact, so it syncs) carries its read hash:
   `enter(b)` in `web/js/dspca.js` (~line 1676) sets `q.read` from
   `b.payload.read` and refits without asking whether that read is cached.
   On any machine but the one that made the read, the fit fails. The
   message says "read the set again", but in bundle mode `plan` is null, so
   `readCard()` draws nothing and there is no "Read again" button: the
   person has no way to do what it says. Not fixed: what a bundle opened on
   another machine should do (re-read automatically from the bundle's set
   and stamps, offer a Read button, or say the read lives on the making
   machine) is the user's call. Left open.

No code changed and there is no CHANGELOG entry.

Next pass: Bluebarry's 11-17 report and shard, any Blackbarry shard on
disk, then Strawbarry's 11-12/11-13 and Blackbarry's 11-13+ reports when
git brings them. Then `git fetch`, then the cloud from `2026-11-14T13:50Z`
(not read this pass). Item 1 above, pass 18's two watches and the Blackbarry
`POST /api/session/state` stalls (pass 19) are open.

## Pass 21: 2026-11-16 (morning, scheduled), 11-15 08:50 to 11-16 08:50

Nothing new. Bluebarry's 11-15 report (build `2026.11.13.7 de71a7fc`) has
0 faults and 0 actions, and there is no 11-14, 11-15 or 11-16 shard. 11-15
was a Sunday. `git fetch` brought nothing: `origin/master` is still
`67277475` and HEAD `de71a7fc`. The cloud, read only, from
`2026-11-14T13:50Z`: 0 `errors` rows and no `activity` rows from any
machine, so no `client.error` rows either. Its newest row is still
Strawbarry's at 22:24Z on 11-13. Floss: 0 open here. I could not see
Strawbarry's tickets this pass (nothing new came by git), so Rain's
`20261109-102332-eca9` counts as still open there.

No code changed and there is no CHANGELOG entry.

Next pass: Bluebarry's 11-16 report and shard (a Monday, the first working
day since 11-13). Then Strawbarry's 11-12 and 11-13 reports and
Blackbarry's 11-13 when git brings them. Then `git fetch`, then the cloud
from `2026-11-14T13:50Z` (nothing has arrived since, so the start does not
move). Pass 18's two watches and pass 19's count of the Blackbarry
`POST /api/session/state` stalls (thirteen since 11-09, with pooled
curation set opens over 30 s beside them) all still stand.

## Pass 20: 2026-11-15 (morning, scheduled), 11-14 08:50 to 11-15 08:50

Nothing new. Bluebarry's 11-14 report (build `2026.11.13.7 de71a7fc`) has
0 faults and 0 actions, and there is no 11-14 or 11-15 shard. 11-14 was a
Saturday. `git fetch` brought nothing: `origin/master` is still `67277475`
and HEAD `de71a7fc`. The cloud, read only, from `2026-11-14T13:50Z`: 0
`errors` rows, 0 `client.error` rows and no activity from any machine. Its
newest row is Strawbarry's at 22:24Z on 11-13. Floss: 0 open here, and
Rain's `20261109-102332-eca9` is still open on Strawbarry.

No code changed and there is no CHANGELOG entry.

Next pass: Bluebarry's 11-15 report and shard. Then Strawbarry's 11-12
and 11-13 reports and Blackbarry's 11-13 when git brings them. Then
`git fetch`, then the cloud from `2026-11-15T13:50Z`. Pass 18's two
watches and pass 19's count of the Blackbarry `POST /api/session/state`
stalls (thirteen since 11-09, with pooled curation set opens over 30 s
beside them) all still stand.

## Pass 19: 2026-11-14 (morning, scheduled), 11-13 09:10 to 11-14 08:50

Covered: Bluebarry's 11-13 report and shard. There is no 11-14 shard yet.
`git fetch` brought two more commits, Shahriar's `7a7f77c8`/`67277475`
(11-13 11:49). `origin/master` is `67277475`, and HEAD is still `de71a7fc`.
With them came Blackbarry's 11-11 and 11-12 reports. Strawbarry's 11-12 and
11-13 reports, and Blackbarry's 11-13, have not come yet. Floss: 0 open
here, and Rain's `20261109-102332-eca9` is still open on Strawbarry. I read
the cloud without writing to it, from `2026-11-13T13:45Z`: 6 `errors` rows,
all Bluebarry's and the same as the shard, and 14 `client.error` rows.

No real fault, so no code changed and there is no CHANGELOG entry.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-11 | Blackbarry (Isabella Piatek) | 0 | 0 actions. Build `2026.11.11.4 03847324` |
| 11-12 | Blackbarry (Isabella Piatek) | 0 | 114 actions, same build |
| 11-13 | Bluebarry (Shahriar) | 0 (6 test) | 256 actions. All six carry `test: true` (1) |
| 11-13 | Blackbarry, Strawbarry | 0 `errors` rows | 424 and 28 actions in the cloud. 14 "stuck" rows with Bluebarry's. Slow, not faults (2) |

1. **The six test faults** are the other session's probes of the
   Extraction Room while it built `2026.11.13.2` to `.7`. All are on the
   real folder `980b57eab496`, and all are flagged by the test client.
   - 11:48:19 `extraction/split`, "keywords must be strings": a
     `TypeError` from `dict(..., **{int(c): ...})` in `_er_direct_fit`.
     That line was written and replaced the same morning. On disk the
     function calls `extractionmod.rebuild_contacts` and no
     `**{int(` is left anywhere in `backend/`. It is the only one of the
     six that was a bug and not a refusal, and it is gone.
   - 13:14:04–05 `extraction/interp`, three in two seconds: "Contact 70
     is not on this shank (1-64)" and "Contact 63"/"Contact 1 needs two
     good contacts above it and two below". These are the refusals of
     `clean_interp`, asked for on purpose.
   - 15:30:37 `extraction/split`, the Contact 63 refusal again, through
     `_er_interp_look`.
   - 16:55:01 `extraction/split`, "Only 1 event between 0.2 and 0.2 min:
     a window keeps at least 8": the refusal of `subset_read` for a time
     window with too few events.
2. **"Stuck" rows** (cloud `activity`): 14. None is `GET /api/link`, and
   none is a `rootcanal/meta` poll.
   - Blackbarry, start-up at 16:50:30Z: `registry` 35 s.
   - Blackbarry, `POST /api/session/state`: 41 s at 17:34:49Z, 33 s at
     17:49:19Z and 32 s at 18:35:11Z, all in Xplorefinder. That is pass
     17's open item, now thirteen times since 11-09.
   - Blackbarry, new this pass: opening a pooled curation set took 32 s
     at 17:54:40Z (`s655a06b22296`) and 31 s at 18:48:13Z
     (`se0c7b6ba6d5a`). `csc/window` took 31 s at 17:49:56Z, right after
     a `session/state` stall, and `csc/open` 31 s at 18:53:53Z. The
     activity lines beside them read "Working on syncs…" and "Checking
     which recordings…", so the server was busy with something else each
     time. I did not measure it. Left open with the item above.
   - Bluebarry at 18:39:32Z and Strawbarry at 20:37:47Z: the start-up
     clusters seen before (`registry` 35 s, `csc/open`, `prefs`,
     `arc/precon/status`).

Builds: Bluebarry's 11-13 report says `2026.11.13.7 de71a7fc`. HEAD is
still `de71a7fc`, and everything from `2026.11.11.5` to `2026.11.13.7`,
with pass 18's `2026.11.13.1`, is uncommitted here. Blackbarry ran
`03847324` on 11-11 and 11-12. That has `2026.11.07.2` (DS-PCA) and not
pass 18's fixes. Strawbarry's newest report is still 11-11, on `24e7b82f`.

Next pass: Bluebarry's 11-14 report and shard. Then Strawbarry's 11-12
and 11-13 reports and Blackbarry's 11-13 when git brings them. Both used
Jarvis on 11-13 and have no cloud `errors` rows. Then `git fetch`, then
the cloud from `2026-11-14T13:50Z`. Pass 18's two watches still stand
(the "every event on one side" cut, and Floss on Strawbarry after it
pulls). Count the `POST /api/session/state` stalls on Blackbarry, and the
pooled curation set opens over 30 s beside them. If they keep coming
together, the thing to find is what holds the server for 30 s while
"Working on syncs" shows.

## Pass 18: 2026-11-13 (morning, scheduled), 11-12 09:00 to 11-13 09:10

Covered: Bluebarry's 11-12 report and shard. There is no 11-13 shard yet.
`git fetch` brought six commits from 11-12: Rain's `f9792b6e` (10:57),
Shahriar's `8c652c84`/`03847324` (13:16) and Aggie's `e7d114ac`/`233b1502`/
`42e0a8e3` (13:53 to 15:17). `origin/master` is `42e0a8e3`, and HEAD is
still `de71a7fc`. With them came Strawbarry's 11-09, 11-10 and 11-11
reports and Blackbarry's 11-10. They also brought eleven reports from Aggie
Krempasky's Mac. It names itself `ip0af550d3.int.uvm.edu-f987` from 11-01
to 11-10 and `ip0af5523d.int.uvm.edu-f987` on 11-11: one Mac, whose network
name changes while the `-f987` stays. One Floss ticket came too. I read the
cloud without writing to it, from `2026-11-12T13:45Z`: 25 `errors` rows,
all Bluebarry's and the same as the shard, and 30 `client.error` rows.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-01 to 11-10 | Aggie's Mac (`ip0af550d3`) | 1 | 11-02 10:33 `cloud.sync` "not answering (no connection)", with nothing around it: the laptop was offline. Not a fault. 25 actions on 11-02, none on the other days. Build `2026.10.30.3 d972b0bd` |
| 11-11 | Aggie's Mac (`ip0af5523d`) | 0 | 0 actions. Build `2026.11.11.4 233b1502`, written 11-12 14:01 |
| 11-09 | Strawbarry (Angelina Woychosky) | 0 (1 test) | 348 actions. The one left out is pass 17's `harness dupes` (DS-PCA), dropped by the `harness` pattern |
| 11-09 | Strawbarry (Rain), Floss | 1 | Floss could not start. **Fixed** (4) |
| 11-10, 11-11 | Strawbarry | 0 | 0 actions |
| 11-10 | Blackbarry (Isabella Piatek) | 0 | 433 actions. Build `2026.11.06.4 06e48c9b` |
| 11-12 | Bluebarry (Shahriar) | 17 (3 distinct), 8 test | (1) **fixed**, (2) older code than was on disk, (3) **fixed**. The 8 test faults are the `hb-1`/`harness-none` pool-fit probes |
| 11-12 | Strawbarry, Blackbarry, DESKTOP-AH45FAE | 0 `errors` rows | 30 "stuck" rows (with Bluebarry's). Slow, not faults (5) |

1. **`extraction/split-preview`, "That cut leaves every event on one
   side."**, five times: 12:42:11 (twice), 13:16:28–29 (twice) and
   15:55:46. Shahriar was dragging the cut on an Extraction Room card:
   delta and PCA on `xm-f7e3cb9cee38-v2`, and at 15:55 the Bite line on
   `xm-500fa6c3c5`. The card's plot runs 4% past the events on each side
   (`drawSplit`). `dragCut` in `web/js/extraction.js` sent wherever the
   pointer was, so a drag to the edge asked for a cut with every event on
   one side. `split_types` in `backend/extraction.py` refused it, and
   `fail()` filed each refusal. The pairs are one preview while dragging
   (the page swallows it) and one at let-go (the page says "Not cut
   there"). Compare splits (`normCut` in `web/js/extraction_compare.js`)
   already keeps its line inside the events. Fixed in `2026.11.13.1`: the
   card's drag follows the same rule. `web/_dev/extraction.html` has a new
   check that drags past the last event. With the fix taken out it fails
   (148 ok, 2 fail). With the fix in, 150 ok.
2. **`extraction/split`, "its X-ray bundle is not on this machine"**, ten
   times from 14:56:50 to :56, on `980b57eab496`. Its v3 had been
   extracted 10 s before, in the new "fitted here" round. v3's records are
   `direct` and have no `bundle`. On disk, `_er_split_arrays` sends a direct
   record to `_er_direct_arrays` before it looks for a bundle, so v3 cannot
   give this message now. The traceback's line numbers (11123, 11044) do
   not match the file (about 11395 and 11179 now). The server was running
   older code than was on disk while the other session built that round.
   After the restart at about 15:51, Bite-line cuts on the same folder went
   through (15:55:48). Old code. I changed nothing.
3. **`rootcanal/workflow-save`, "There is no saved pool None to use as the
   target."**, at 12:01:36 and 12:01:47 (`kind: pspike`). The new P-spike
   workflow `4e5ce690d4b1` was saved at 12:02:05, with the target "PTEN
   Baseline v2 (Optimized parameters)". A new workflow's pools are found by
   name (`byNick` in `openBuilder`, `web/js/rcworkflow.js`): "PTEN Baseline",
   then "PTEN ALL PTEN Baseline Full Incisor". Both are archived in the
   shared prefs (`0fb7e710f1b9`, `f669e8c87dc9`). The one on show is named
   "… v2 (Optimized parameters)", and `byNick`'s "v2" rule allows nothing
   after the number. So the builder opened on "Select pool", Save sent
   `{artifact_id: null}`, and `_wf_pool` printed the null. Fixed in
   `2026.11.13.1`. Save and Preview now say which pool to pick, using the
   button's own words, and send nothing. The server's words never say
   "None". `web/_dev/rcworkflow.html` has a new section, "A POOL NOT YET
   PICKED" (3 checks). With the fix taken out, Save goes through and the
   section throws at its next step (127 ok, 3 fail). With it in, 186 ok.
   `tools/check_wf_pool_unpicked.py` gives 6 ok, and 3 fail with `--head`.
   **For the user:** whether a new workflow should start on the renamed
   pools. Which pools it starts on is your choice, so the defaults are
   left as they are.
4. **Floss on Strawbarry, ticket `20261109-102332-eca9`** (Rain, 11-09
   10:23, `2026.11.06.4`). The ask: "When selecting Panning from Toolkit,
   'Reading Panning's sets' shows up for a long time … This should be much
   faster to load." Floss failed at once with "[WinError 2] The system
   cannot find the file specified". The ticket has no `head` and no `run`,
   so it stopped in `_prepare`, while copying the code. The message names
   no file, so a program could not be started. The only one `_prepare`
   starts is git, and `floss._git` asked for plain "git". Every other git
   call in Jarvis goes through `store.git_exe()`, made on 10-07 for a
   computer that has only GitHub Desktop's git. That is how Strawbarry's
   reports get their commit. Fixed in `2026.11.13.1`: `_git` uses
   `store.git_exe()`. `tools/check_floss_git.py` hides git from PATH.
   Before the fix it gives the ticket's own error, and after it, 2 ok.
   `tools/check_floss.py` still gives 8 ok. Needs a restart, and Strawbarry
   gets it when it pulls. I cannot see Strawbarry's PATH, but nothing else
   in `_prepare` gives that message. `inside.py`, `notes.py`, `sanity.py`,
   `sysinfo.py` and `weekly.py` also call plain "git". No fault has come
   from them, so I left them alone. **For the user:** Rain's ask itself
   (Panning's sets are slow to load) is a speed request, not a fault, and I
   did not look into it. The ticket is still open in
   `tools/floss_inbox.py --remote`. I did not mark it, because it is
   Strawbarry's file.
5. **"Stuck" rows** (cloud `activity`): 30. None is `GET /api/link`.
   - Bluebarry: `GET /api/rootcanal/meta` took 32–35 s four times, ten
     minutes apart (15:48, 15:59, 16:09 and 16:19Z). That is the Meta
     Workflow page's own poll (`web/js/rcmeta.js`). The route reads the
     payload of every Root Canal workflow to find the Ambiguous ones, and
     those snapshots are 5–6 MB each. I did not measure it. Also
     `GET /api/rootcanal/workflows` took 51 s (20:51Z) and 31 s (21:44Z),
     and `rootcanal/candidates` 35 s (17:30Z). There was one 5.4 s
     longtask (17:02Z). The cluster of ten at 16:51Z is a restart. These
     are the other session's Root Canal pages, still being built. Slow, not
     broken; left open.
   - Strawbarry at 18:12:55Z and Blackbarry at 18:19:20Z: the start-up
     clusters seen before (`registry` 35 s, `csc/open`, `prefs`, `firstrun`
     and others).
   - Blackbarry: `POST /api/session/state` took 42 s at 18:27:24Z
     (Xplorefinder), then "Working on a curation set" took 31 s at
     18:31:43Z. That is pass 17's open item, ten times since 11-09.
   - DESKTOP-AH45FAE is Rain's: 17 actions since 10-15, the last at 21:56Z
     on 11-12. "Reading the recording list" took 34 s at 21:55:04Z, a
     first start.

What changed, all in `2026.11.13.1` and uncommitted:
- `web/js/extraction.js`, in `dragCut` (around lines 1093–1113): `u`,
  `inside`, and `inside(...)` around the pointer's place.
- `web/js/rcworkflow.js`: `missingPool` and `sayMissingPool` just above
  `previewBuilder` (around 4285–4311), and one line in `saveBuilder`
  (around 4336).
- `backend/app.py`: `WF_POOL_UNPICKED` and the `if not aid` at the top of
  `_wf_pool` (around 17033–17050).
- `backend/floss.py`, in `_git` (around 163). That file had no other
  uncommitted work.
- Checks: `web/_dev/extraction.html` ("PAST THE LAST EVENT", around 453),
  `web/_dev/rcworkflow.html` ("A POOL NOT YET PICKED", around 1144), and
  the new `tools/check_wf_pool_unpicked.py` and `tools/check_floss_git.py`.

Every other hunk in `app.py`, `extraction.js`, `rcworkflow.js` and the two
harnesses is the other session's uncommitted 11-11 and 11-12 work. With
everything on disk: `extraction.html` 150 ok, `rcworkflow.html` 186 ok,
`rcmeta.html` 31 ok, `tools/check_rcmeta_persist.py` 7 ok,
`tools/check_wf_border_lend.py` 7 ok. As in pass 17, each harness server's
start rewrote `GUI_logs/prefs/workbench@desktop-4h65ai7-d565.json` as it
merged prefs. Only its `updated` stamp is from today, and no value came
from a harness.

Builds: Bluebarry's 11-12 report says `2026.11.12.4 de71a7fc`. HEAD here is
still `de71a7fc`. The other session's `2026.11.11.5` to `2026.11.12.5`,
pass 17's `2026.11.12.1` and this pass's `2026.11.13.1` are all
uncommitted. Strawbarry ran `24e7b82f` from 11-09 to 11-11, and Blackbarry
`06e48c9b` on 11-10. Neither has pulled past `b896bd29` yet, so neither
has `2026.11.07.2` (DS-PCA). Aggie's Mac ran `d972b0bd` until 11-10, and
`233b1502` from 11-12, which has it.

Next pass: Bluebarry's 11-13 report and shard. Then Strawbarry's and
Blackbarry's 11-12 reports when git brings them. Both used Jarvis on 11-12
and have no cloud `errors` rows. Then `git fetch`, then the cloud from
`2026-11-13T13:45Z`. If "That cut leaves every event on one side" appears
on a Jarvis loaded after this change, find out which page sent it: the
card (`extraction.js`) or Compare. If Floss fails on Strawbarry after it
pulls past this change, run `tools/check_floss_git.py` there. Count the
`POST /api/session/state` stalls and the `rootcanal/meta` polls over
30 s.

## Pass 17: 2026-11-12 (morning, scheduled), 11-09 08:50 to 11-12 09:00

The scheduled passes of 11-10 and 11-11 did not run. Both stopped as they
started because of a usage limit ("weekly limit", then "5-hour limit"; see
`%LOCALAPPDATA%\JarvisTriage`). So this pass covers three days.

Covered: Bluebarry's 11-09, 11-10 and 11-11 reports and shards. The
reports that came by git in `de71a7fc` (11-11 15:52): Strawbarry's 11-06
to 11-08 and Blackbarry's 11-05 to 11-09. The shard `11-09@Strawbarry`.
`git fetch` brought nothing new: `origin/master` is `de71a7fc`, the same as
HEAD. Floss: 0 open. I also read the cloud, without writing to it, from
`2026-11-09T13:45Z`: 32 `errors` rows (the same records as the shards) and
53 `client.error` rows. Strawbarry has no activity after 11-09 21:29Z.
Blackbarry's last activity is at 11-10 20:55Z, and its 11-10 report has not
come by git yet.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-05 | Blackbarry (Isabella) | 1 | `cloud.sync` HTTP 520, already read in pass 12 from the shard. Not a fault |
| 11-06 | Strawbarry (Rain) | 0 | 243 actions, build `2026.11.06.1 47b7b5c1` |
| 11-06 to 11-08 | Blackbarry | 0 | 0 actions |
| 11-07, 11-08 | Strawbarry | 0 | 0 actions |
| 11-09 | Blackbarry (Isabella, Avery Sullenberger) | 0 | 353 actions, build `2026.11.06.4 a76eae4b` |
| 11-09 | Strawbarry (Angelina Woychosky) | 1 (shard and cloud; no report yet) | DS-PCA opened on a harness seed. This is pass 14's fault, on code without its fix (1) |
| 11-09 | Bluebarry (Shahriar) | 0 (16 test) | X-ray Many and DS-PCA harness probes |
| 11-10 | Bluebarry | 0 (10 test) | one is a real bug behind a test flag, already fixed by the other session (2) |
| 11-11 | Bluebarry | 0 (5 test) | one is a real race behind a test flag. **Fixed** (3) |
| 11-09 to 11-11 | all three | 52 "stuck" rows, 1 other | slow, not faults. One pattern is left open (4) |

1. **Strawbarry `dspca/plan`, "This set (harness dupes) is not attached
   to a recording"**, 11-09 at 21:54:02Z (16:54 local), Angelina Woychosky,
   with no `test` flag. It is the fault pass 14 fixed in `2026.11.07.2`.
   The traceback's line numbers (8532, 4998) match `24e7b82f`, Rain's merge
   on Strawbarry at 10:19 that day, and the commits after it up to
   `a76eae4b`. None of them has `firstReadable` in `web/js/dspca.js`. The fix was committed only on 11-11 at 15:52, in
   `b896bd29`. So this is the old code, not a failed fix. There is no
   activity row after 21:29Z, so nothing shows anybody picking the set: the
   panel opened on it by itself, as on 11-07.

   Why that set: the seed `5360afb7c67c` (HARNESS m99 s1, `harness dupes`,
   added by Debug_Bot on 10-22, no gid) is the **newest** dentate spike set
   in the bank, and DS-PCA's list is newest first. The seed is in git
   (`GUI_logs/event_bank/harness_m99_s1_5360afb7c67c@barrylab-d8e8.json`
   and `@desktop-4h65ai7-d565.json`, committed 11-03 in `6bb57fc1`), so
   every clone has it. It is one of **80 harness seeds in the bank in git**
   (229 files, all added by Debug_Bot between 09-21 and 10-22). 29 of the
   93 curated DS sets in the bank are such seeds, none of them on a
   recording. Braces opens on the first set that has a gid, and DS-PCA now
   opens on the first readable one, so neither opens on a seed by itself.
   The seeds are still listed in both. **For the user:** whether to take
   the 80 seeds out of the shared bank. It changes everybody's bank.
   Deleting the files here would only leave uncommitted deletions, and
   other clones keep their copies unless a tombstone removes them. So it
   belongs in the app's own delete, and it is your decision. I changed
   nothing.
2. **Bluebarry `extraction/round2`, "name 'np' is not defined"**, 11-10 at
   17:02:43, `test: true`. This was a real bug behind a test flag.
   `_er_round2_rows` in `backend/app.py` called `np.mean` without importing
   numpy, so Round II would have failed for anybody. That was the day the
   Extraction Room first shipped (`2026.11.10.1`). The other session has
   fixed it: the function now starts with `import numpy as np`, and that
   is committed (`b896bd29`). `web/_dev/extraction.html` drives Round II.
   No check added.
3. **Bluebarry `rootcanal.meta.state`, "[WinError 32] The process cannot
   access the file because it is being used by another process:
   ...rcmeta\runs.json.part -> ...rcmeta\runs.json"**, 11-11 at 15:29:16.
   It was `test: true`, from the harness server, with no request around
   it. It is a real race. When Run is pressed on a Meta Workflow, the
   request (`api_rootcanal_meta_run`) and the run's own thread
   (`_meta_loop`) each call `_meta_persist(force=True)` at the same moment.
   Both wrote through the one scratch name `runs.json.part`. On Windows,
   while one writer holds the scratch file, the other's rename fails. I
   measured it standalone: two writers at once collide in 186 of 200 tries.
   For a person, pressing Run would have filed this as a real fault. The
   run itself goes on.

   Fixed in `2026.11.12.1`. A lock (`_META_WRITE`) lets one writer in at a
   time. A copy of the runs is taken whole under it. The write goes through
   `shards.write_json_atomic`, which uses a private scratch name and retries
   the rename. `tools/check_rcmeta_persist.py` compiles app.py's own
   `_META_*` lines and `_meta_persist` against a temp folder, so nothing
   under GUI_logs is touched. On the code on disk: 7 ok, five runs in a
   row. With `--head`: 2 of 7 fail, with "being used by another process",
   and with "Access is denied" when something holds runs.json open.
   `rcmeta.html` still passes (31 ok), and so does
   `tools/check_wf_border_lend.py` (7 ok). Needs a restart. **My hunks in
   `backend/app.py` are the two at `_META_SAVED` / `_meta_persist` (around
   lines 17376 and 17410).** The other hunks there (`import collections`,
   and the Extraction Room's `_er_splits` and the rest) are the other
   session's uncommitted `2026.11.11.5`/`.6` work.
4. **"Stuck" rows** (cloud `activity`, `where: stuck`): 52 of them. There
   was also one `arc.spark.clipping` on Bluebarry at 11-10 21:17:43Z. It
   came from port 8791 (the harness server), which asked for a 7 s window
   on purpose. None of the rows is `GET /api/link`, so pass 11's fix holds.
   - Most are clusters of four to six routes passing 30 s at the same
     moment. Strawbarry, 11-09 15:21–15:24Z (Rain, just after start-up:
     `registry` took 35 s). Blackbarry, 11-09 and 11-10 (Isabella and
     Avery). Passes 12 and 13 saw the same.
   - **`POST /api/session/state` (saving how a recording is being viewed)
     took 30 to 57 s nine times.** Blackbarry on 11-09 at 15:50, 15:59
     (57 s), 16:32 and 17:07Z, and on 11-10 at 18:56, 20:16 and 20:41Z.
     Strawbarry on 11-09 at 15:24 and 18:42Z. Pass 12 saw it once and
     asked to watch for it. Each time, the feed lines show "Checking which
     records have reached the shared database" or "Working on syncstate"
     starting a few seconds before. Then comes "Working on this recording",
     and nothing more. At 20:16:49Z on 11-10 the save was the only slow
     request (36.5 s), so it is not only the browser queueing behind other
     slow requests. `STORE.upsert_session` holds the store's lock (`_LOCK`
     in `backend/store.py`) for the whole save, so something else holding
     that lock is a guess. I did not measure it, and the route behind that
     feed line (`api_cloud_items` in `backend/syncitems.py`) does not take
     the lock itself. Left open: it is slow, not broken, and finding what
     holds it up needs a measurement on Blackbarry.
   - Bluebarry: `dspca/raster` 34 s (11-09 22:24Z), and on 11-11
     `doppler/estimate` 31 s, `extraction/extract` 30 s and 35 s, and
     `rootcanal/candidates` 38 s. That is heavy work during the other
     session's development. Not faults.

A side effect of this pass: the harness server for `rcmeta.html` (08:59)
rewrote `GUI_logs/prefs/workbench@desktop-4h65ai7-d565.json`. As it started,
it merged in Blackbarry's prefs changes of 11-09, which had come by git:
`xf_simplify_panning`, `panning_at`, `gobble`, Blackbarry's theme and its
`jarvis` flag. Each carries its 11-09 time, and the merged values are the
ones every Jarvis already reads. No value came from the harness. Bluebarry's
own Jarvis does the same on its next start, so I left the file as it is.

Builds: Bluebarry's reports say `2026.11.09.4`, `2026.11.10.1` and
`2026.11.11.4`, each with `11fcd58a`. The commit is read once, when Jarvis
starts, and HEAD here stayed at `11fcd58a` until `b896bd29` at 15:52 on
11-11. So that commit is correct, not a sign of a stale build. Everything
up to `2026.11.11.4` is committed and on origin (`de71a7fc`).
`2026.11.11.5` and `.6` (the other session's) and `2026.11.12.1` (this
pass) are uncommitted. On 11-09 Strawbarry ran code from `24e7b82f` or a
little later, but before `b896bd29`. Blackbarry
ran `2026.11.06.4 a76eae4b`. Neither has `2026.11.07.2` (DS-PCA) until
it pulls past `b896bd29`.

Next pass: Bluebarry's 11-12 report and shard. Then Blackbarry's 11-10
report and Strawbarry's 11-09 report, when git brings them. Then `git
fetch`, then the cloud `errors` and `client.error` rows from
`2026-11-12T13:45Z`. If `rootcanal.meta.state` appears again on a Jarvis
started after this change, run `tools/check_rcmeta_persist.py` first. If
DS-PCA opens on "harness dupes" on a machine past `b896bd29`,
`firstReadable` has failed. Count the `POST /api/session/state` stalls
again.

## Pass 16: 2026-11-09 (morning, scheduled), 11-08 08:50 to 11-09 08:50

Nothing new. Bluebarry's 11-08 report (build `2026.11.06.4 11fcd58a`,
written 18:16): 0 faults, 0 actions. Jarvis was running but nobody used
it. There is no 11-08 or 11-09 shard. `git fetch` brought nothing:
`origin/master` is still `83b3c701` (`.DS_Store` only). Strawbarry's
11-06 and Blackbarry's 11-05 reports have still not come by git. Floss:
0 open. In the cloud, read only, from `2026-11-08T13:45Z`: 0 `errors`
rows, 0 `client.error` rows and 0 `activity` rows from any machine. As a
control, the same query from `2026-11-07T13:45Z` returns pass 15's 15
Bluebarry errors and 78 actions, so the query works and the silence is
real. `tools/check_wf_border_lend.py` still passes (7 ok). No code
changed. `2026.11.07.1` to `.3` are still uncommitted.

Next pass: Bluebarry's 11-09 report and shard. Then Strawbarry's 11-06
and Blackbarry's 11-05 reports when git brings them. Then `git fetch`,
then the cloud `errors` and `client.error` rows from `2026-11-09T13:45Z`.

## Pass 15: 2026-11-08 (morning, scheduled), 11-07 13:05 to 11-08 08:50

Nothing new. Bluebarry's 11-07 report (build `2026.11.06.4 11fcd58a`):
0 faults, 97 actions, 15 left out. Those are the shard's 15 records,
all read in pass 14 (the `harness dupes` row is left out by the
`harness` pattern). The shard has nothing after 13:06, and there is no
11-08 shard. `git fetch` brought nothing new: `origin/master` is still
`f26427e1`/`83b3c701` (`.DS_Store` only). Floss: 0 open. In the cloud,
read only, from `2026-11-07T13:45Z`: the same 15 Bluebarry `errors`
rows, 0 `client.error` rows, and activity only from Bluebarry (78
rows, 17:54Z to 18:27Z). No other machine ran Jarvis on 11-07.
`tools/check_wf_border_lend.py` still passes (7 ok). No code changed.
`2026.11.07.1` to `.3` are still uncommitted.

Next pass: Bluebarry's 11-08 report, if Jarvis runs today (a Sunday).
Then Strawbarry's 11-06 and Blackbarry's 11-05 reports when git brings
them. Then `git fetch`, then the cloud `errors` and `client.error` rows
from `2026-11-08T13:45Z`.

## Pass 14: 2026-11-07 (afternoon, by hand), 08:50 to 13:05

Covered: the raw shard `11-07@desktop-4h65ai7-d565` (no report yet), the
Floss inbox (`tools/floss_inbox.py --remote`: 0 open), `git fetch` (nothing
new), and the cloud `errors` and `client.error` rows from `13:50Z`, read
only. Nothing from other machines. Note for the next pass: the cloud
`errors` table has `where_`, not `where`, and neither table has `user`.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-07 | Bluebarry | 1 (9 test) | fixed in `2026.11.07.2` (1) |

1. **`dspca/plan` at 12:56:05, "This set (harness dupes) is not attached
   to a recording".** `harness dupes` is `web/_dev/bankdupes.html`'s seed,
   banked into the LIVE app's bank for a few seconds (the harness was run
   against the live app, not `tools/harness_run.ps1`). A top-level window
   on the live app, so no `X-Barry-Test`, opened DS-PCA in those seconds.
   `loadCandidates` in `web/js/dspca.js` auto-picked `cands[0]`, the newest
   set, although `/api/dspca/candidates` had marked it `readable: false`.
   Any real set with no gid would do the same. It now uses
   `firstReadable`, the recording picker's rule. `web/_dev/dspca.html` has
   three new checks (308 ok). The 9 test faults are Root Canal and
   `ui/mode.bounce` harness probes.

## Pass 13: 2026-11-07 (morning, scheduled), 11-06 08:50 to 11-07 08:50

Covered: Strawbarry's 11-05 report (on disk since 11-06 12:11),
Bluebarry's 11-06 report and the raw shard `11-06@desktop-4h65ai7-d565`.
There is no 11-07 shard yet. `git fetch` brought `f26427e1`/`83b3c701`
(Shahriar, 11-06 15:21), which changed only `.DS_Store`, with no report.
I also read the cloud, without writing to it: the `errors` table from
`2026-11-06T13:50Z`, and the `activity` table's `client.error` rows from
the same time. The column is `action`, not `kind`, and `errors` has no
`shard` column. The cloud's last activity row is Bluebarry's, at 22:22Z
on 11-06.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-05 | Strawbarry (Aggie Krempasky) | 0 | 297 actions, build `2026.11.05.5` |
| 11-06 | Bluebarry (Shahriar) | 0 (34 test) | all `test: true`, from the other session's Root Canal harness runs (1) |
| 11-06 | Strawbarry (Maddie Massad, Aggie, Rain) | 0 (cloud) | 241 actions, nothing in `errors`. Its report has not come by git yet |
| 11-06 | both | 20 `client.error` rows | 18 "stuck" (slow), 1 longtask, 1 from a script run in the page. None is a fault (2) |

1. **Bluebarry's 34 test faults** came in two runs, 13:11–13:14 and
   16:28–17:19 local: `rootcanal/fit` and `pool-fit` probes on
   `harness-none`, `harness-nope`, `hb-1` and `hb-other`. Three were
   different: **`rootcanal/pool-fit`, "PTEN m51 s1 2025-04-08 is in this
   pool twice: as the read cached here (not banked) and as the read
   cached here (not banked)"**, at 16:56:56, 17:07:23 and 17:08:30. That
   was `web/_dev/rootcanalpool.html` ticking m51 s1's DS set and its
   Panning set. Panning's sets became pool candidates on 11-06, in the
   other session's uncommitted work. That session has since made the
   harness pick recordings by gid, and made the picker swap one set for
   the other (`toggleMember` and "Select all" in `web/js/rootcanal.js`).
   The server refused correctly. I changed nothing. **For the other
   session:** when both members are reads cached here,
   `_rootcanal_member_kind` in `backend/app.py` describes them in the
   same words, so the refusal does not say which one to keep. The
   members already carry `set_type` ("ds" or "pooled"), so the wording
   could name "its DS set" and "its Panning set". A person would only
   see this with a pool saved holding both, before the picker's guard
   existed. That pool's two rows have different ids, so the row's "counted
   twice" warning would not show either. I left it alone because it is
   that session's feature and still in progress.
2. **`client.error` rows in `activity`:**
   - **First registry read after a start, 30–35 s, three times.**
     Strawbarry at 17:12–17:13Z (Aggie, right after "Ready"):
     `GET /api/registry` took 30 s, and `csc/window`, `vacc/signin/state`,
     `presets/support_panels` and `people` each waited about 30 s
     behind it ("arranging recordings 50 of 2,039"). Bluebarry at
     17:18Z: ten routes at 30–35 s just after the 12:17 local restart
     ("Loading the analysis libraries — done in 15.2 s"), on a page left
     open since the day before. Bluebarry at 19:39Z: `registry` 34.6 s
     and `csc/window` 30.4 s just after "Ready". Pass 12 saw the same on
     Strawbarry on 11-05. The small routes that wait are likely queued
     in the browser behind the slow ones, not held by the server. I did
     not measure that. It is slow, not broken. Whether to warm the
     registry at start-up is a performance choice and is left open.
   - Strawbarry at 18:02:34Z (Maddie Massad): ToolKit's curation pane
     spinner ("reading the curation sets", then "reading the recording
     registry", `web/js/toolkit.js` ~1620) ran 30 s after they left
     Panning. Its last request was `/api/vacc/knows` matching 2,039
     recordings, which reads the registry. It is the same slowness as
     above. They went on working a minute later.
   - Bluebarry at 18:00:26Z (13:00 local): "Uncaught TypeError: Cannot
     read properties of null (reading 'click')" at `<anonymous>:6:78`.
     The only thing around it is `link.scope` rows a minute apart in the
     Sessions view. That is a script run inside the live page (CDP or
     the console), most likely the other Claude session driving the app,
     not Jarvis's own code. It is not a fault.
   - Bluebarry at 22:19:11Z: a 1.0 s longtask during Root Canal pool
     work. Not a fault.
   - None of the `stuck` rows is `GET /api/link`, so pass 11's fix holds
     everywhere. There was no repeat of pass 12's 34 s
     `POST /api/session/state`.

`tools/check_wf_border_lend.py` still passes (7 ok) on the code on
disk. The other session went on editing `_wf_definition` on 11-06.
"No border to lend" did not appear anywhere.

Builds: Bluebarry's 11-06 report says `2026.11.06.4 11fcd58a`.
Everything up to `2026.11.06.4`, including passes 11 and 12, is now
committed and on `origin/master` (`git log origin/master..HEAD` is
empty). Strawbarry ran `2026.11.05.5` on 11-05, so it had pass 11's
fixes but not `2026.11.05.6`'s workflow fix. The other session's Panning
pool work is still uncommitted, so it is on Bluebarry only. No code
changed this pass, so there is no CHANGELOG entry.

Next pass: Bluebarry's 11-07 report, if Jarvis runs today (a Saturday).
Then Strawbarry's 11-06 report and Blackbarry's 11-05 report when git
brings them. Blackbarry used Jarvis on 11-05 but has written no report
since 11-04. Then `git fetch`, then the cloud `errors` table and
`activity` `client.error` rows (`action=eq.client.error`) from
`2026-11-07T13:45Z`.

## Pass 12: 2026-11-06 (morning, scheduled), 11-05 09:05 to 11-06 08:50

Covered: Bluebarry's 11-04 and 11-05 reports, Blackbarry's 11-02 and 11-04
reports (on disk since 11-05 13:53), and the raw shards
`11-05@desktop-4h65ai7-d565` and `11-05@Blackbarry`. `git fetch` brought
`a1e00da3` ("Lock", and two "Curation" commits), with no report in them.
I also read the cloud, without writing to it: the `errors` table from
`2026-11-05T14:05Z` (the column is `where_`, not `where`), and the
`activity` table's `client.error` rows from the same time. Strawbarry
has no 11-05 report here yet.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-04 | Bluebarry | 0 (58 test) | as pass 11 read from the shard |
| 11-02 | Blackbarry (Isabella) | 1 | "JWT issued at future": the one pass 9 fixed, arriving again by git |
| 11-04 | Blackbarry | 0 | 0 actions, build `2026.10.30.3` |
| 11-05 | Blackbarry | 1 (shard) | `cloud.sync` HTTP 520 at 18:36Z: Supabase was not answering. Jarvis backed off as it should. Not a fault |
| 11-05 | Bluebarry (Shahriar) | 3, 2 distinct (78 test) | both Root Canal Workflow. Already fixed by uncommitted `2026.11.05.6`. **Check added** (1) |
| 11-05 | all | 5 "stuck" rows | slow, not faults (2) |

1. **`rootcanal/workflow-save`, "'Verified P-Spike' has not been run yet,
   so it has no border to lend"**, kind `ambiguous`, at 17:06:50 and
   17:07:10. Here is what happened, from the artifact `abe99ac5d1b6`:
   - v1 was the definition, at 16:24:10;
   - v2 was the run, at 17:04:05, with 1381 kept;
   - v3 was the same definition saved again at 17:04:09 ("Definition
     changed"), with no run of its own.

   `_wf_definition` read only the newest version, so it found no run.
   The other Claude session's uncommitted `2026.11.05.6` fixes exactly
   this with `_wf_last_run` (`backend/app.py` changed at 17:08). The
   tracebacks are the code from before that change: their line numbers
   are older, and the message has no "Run it first". Nothing checked the
   fix, so I added `tools/check_wf_border_lend.py`. It builds that history
   in memory and touches nothing under GUI_logs. On the code on disk:
   7 ok. With `--head` it compiles HEAD's own `_wf_definition` and
   `_wf_current` into the process: 3 of 5 fail, with Shahriar's exact
   message. I did not edit the other session's files. My only changes
   are the new check and the CHANGELOG entry `2026.11.06.1`, which is a
   check only and needs no reload.

   **`rootcanal/workflow-run`, "5 of the hand-sorted set(s) could not be
   measured here … Read it first"** at 16:24:23 (build `2026.11.05.5`,
   the version stamped on v1). It was a refusal with instructions, not a
   crash. `2026.11.05.6` now makes the run prepare the sets itself. The
   real run at 17:04:05 then measured them (1381 kept). No check added:
   `web/_dev/rcworkflow.html` (65 checks in that session's entry) covers
   the new run path.
2. **"Stuck" rows** (cloud `activity`, `where: stuck`):
   - Strawbarry, 15:22Z and 15:27Z: the old record format, with the route
     after the feed lines. The second one is `GET /api/link` (37 s), so
     Strawbarry was on a build older than `2026.11.05.1` then, as pass 11
     said to expect.
   - Strawbarry, 17:32Z: the new format. `GET /api/registry` took 30 s
     just after start-up ("Ready", then "Reading the recording list"):
     the first registry read is slow.
   - Blackbarry, 19:04Z and 19:07Z: the new format, so Blackbarry had
     updated past `2026.10.30.3` by then. `POST /api/csc/window` and
     `POST /api/session/state` each took 34 s while a curation set was
     being worked on, 30 minutes after the 520. A save of session state
     taking 34 s is odd. Watch for it again. With one row there is
     nothing to go on.

Not changed: on 11-05 at 15:22 and 15:38, two `dspca/plan` "harness dupes"
rows had no `test` flag. The report already left them out by the
`harness` pattern, so a harness was running against the live app at
those times.

Builds: Bluebarry's 11-05 report says `2026.11.05.6 f85d2b51`. That is
the server that wrote it at 18:05, not the one that hit the faults.
`2026.11.05.6` and `2026.11.06.1` are uncommitted, so no other machine
has the fix yet. Bluebarry needs a restart after 17:08 on 11-05 to run
it.

Next pass: Bluebarry's 11-06 report, and Strawbarry's and Blackbarry's
11-05 reports when git brings them. Then `git fetch`, then the cloud
`errors` table (`where_`) and `activity` `client.error` rows from
`2026-11-06T13:50Z`. If "no border to lend" appears again on a build
with the fix committed, that is a real failure of `_wf_last_run`. Run
`tools/check_wf_border_lend.py` first.

## Pass 11: 2026-11-05 (morning, scheduled), 11-04 08:50 to 11-05 09:05

Covered: Strawbarry's 11-03 report (already at HEAD, `0aa728fe`), the raw
shards `11-04@Strawbarry` (synced) and `11-04@desktop-4h65ai7-d565`, and
the cloud, read-only: the `errors` table from `2026-11-04T13:50Z`
(`machine=neq.Bluebarry`; it has no `test` column either), Strawbarry's
`activity` around its fault, and every `client.error` row since 11-03.
`git fetch` brought `762235c0`/`ab65b008` (Rain, 11-04 16:05), with no
report in them. **Bluebarry has no 11-04 report:** its Jarvis stopped at
16:16 local, before 18:00, and nothing is listening now. The report gets
written on the first tick after it starts again.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 11-03 | Strawbarry (Rain) | 0 | 141 actions |
| 11-04 | Strawbarry (Rain) | 1 | `csc/window` WinError 3 after a folder rename. **Fixed** (1) |
| 11-04 | Bluebarry | 0 (58 test) | all `test: true`; 6 of them a real race behind a test flag. **Fixed** (2) |
| 11-03, 11-04 | both | 229 "stuck" rows | `client.error` / `where: stuck` in **activity**, not errors. 210 + 11 were false. **Fixed** (3) |

What changed (CHANGELOG `2026.11.05.1`):

1. **Strawbarry `csc/window`, "[WinError 3] The system cannot find the
   path specified: Y:\...\KCNT1_529_s1apr17\...\CSC1.ncs"** at 20:02:44Z.
   The cloud activity shows Rain opening 529 s1 at 19:45 and 19:51Z, then
   rescanning KCNT1_526, 529, 524 and 521 from 19:56Z: the folders were
   being renamed to the `m###` pattern (`KCNT1_m529_s1_apr17`, registry
   row `m529_s001_2026-04-17_12-55-27`, made 20:03Z). `_SESSIONS` kept the
   opening of the old folder, so the window read a file that was gone, and
   every later read of that path would have failed the same way. Now
   `_session_gone` in `backend/app.py` (only after a failed read, so no
   stat on Y: per window) lets go of the stale opening and says it plainly.
   `tools/check_csc_folder_gone.py`: 4 of 8 fail with it out, with exactly
   Rain's WinError 3; 8 ok with it in. Needs a restart.
2. **Joe export list, "cannot identify image file ...joepub\all\fig_P2_2.png"**
   (6 times, 14:31 and 15:14–15:15 local, each a different PNG, all whole
   now: 839 checked). `joefigs._save` writes PNGs in place, and
   `joeexport._preview` read one mid-write while the other session was
   redrawing tab 11–13's sets. They were `test: true` only because a
   harness asked; a person with tab 10 open during a redraw gets the same
   500. Now an unreadable PNG keeps its last preview (or none) and the
   next listing makes it. `tools/check_joeexport_preview.py`: 3 of 7 fail
   with it out, 7 ok with it in. Needs a restart. I did not make
   `joefigs._save` write atomically: the PDFs and SVGs it writes are
   published too, and that is the other session's code.
3. **"Stuck" reports (new since `2026.11.03.x`, `web/js/solid.js` §4).**
   They go to the `activity` log as `client.error`, `where: "stuck"`, so
   **the day reports and the error shards never show them: read them from
   activity**. Of 268 rows since 11-03, 209 on Bluebarry and 11 on
   Strawbarry were xplore's `GET /api/link`, the long poll the server
   holds for 25 s on purpose. It was counted as a foreground request; past
   30 s it was filed once per 10 minutes per window, 12 an hour all night
   with nobody there. Held polls are now skipped (they still count as
   movement, as before). Also, the record put its route after 20 feed
   lines and was cut at 4000 characters, so 27 rows lost what they were;
   the route and kind now come first. `solid.html` has a new section: a
   40 s plain request is filed (the control), a 40 s link poll is not.
   1 fail with the skip taken out, 78 ok with it in. A page reload is enough.

Not changed, for the record:

- The other "stuck" rows are real but slow, not faults: Strawbarry's
  `csc/open`, `csc/window`, `registry`, `incisor/estimate`,
  `incisor/batch/plan`, `prefs`, `pick` and `prospector/accept` each went
  past 30 s on 11-04 while Rain worked off Y:. Worth watching if they grow.
- 4 registry records still point at the old 529 s1 folder (`sb63dd2b3ae81`,
  `sbc0daa6c7ae5`, `s480a3e4d88d9`, `sb1b95b460487`), all four the same
  folder under different gids, and 2 at the old 529 s2 folder
  (`s6435991bf573`, `s83c30a8c2649`). I checked only 529; 521, 524 and 526
  were rescanned the same afternoon and likely look the same. Which to
  retire after a rename is a registry decision; I did not touch them.
- `tools/check_joeexport_race.py` failed once right after
  `check_joeexport.py`: "[WinError 5] Access is denied" renaming a Prism
  zip's `.part` over the zip, most likely a scanner holding the fresh zip.
  It passes alone (5 ok). The Prism zip path does not retry the
  `os.replace`; nobody has hit it in the app yet.
- This pass's harness run touched `prefs/workbench@desktop-4h65ai7-d565.json`
  at 09:00:01: only its `updated` stamps moved, no values.

Open items B and C and the double-pool note stand as pass 6 left them.

Builds: Strawbarry ran `2026.11.03.2` (`0aa9ad6d`) on 11-04, older than
everything today. `2026.11.05.1` is uncommitted, so no other machine has it.

Next pass: Bluebarry's 11-04 report (written when its Jarvis next starts)
and 11-05. Then `git fetch`, then the cloud `errors` table from
`2026-11-05T14:05Z`, then the `activity` table's `client.error` rows with
`where: stuck` from the same time. If `/api/link` still appears there, it
is a machine on a build older than `2026.11.05.1`.

## Pass 10: 2026-11-04 (morning, scheduled), 11-03 07:50 to 11-04 08:50

Nothing new. Bluebarry's 11-03 report: 0 faults, 639 actions, 18 left
out, all `test: true` in the shard: 12 Errors-panel "Test error"
(`selftest`), 2 `dspca/plan` on "harness dupes" and 4 `ui/mode.bounce`,
all from `_dev/stratacheck.html` on port 8791. No 11-04 shard yet.
`git fetch` brought `0aa32f2a` (11-03 13:48) with Strawbarry's 11-02
report: 0 faults, 6 actions. The cloud `errors` table, read-only, has no
row from any other machine since `2026-11-03T12:50Z`. Strawbarry did 132
actions on 11-03 (last at 21:41Z) and filed nothing.

One note for open item **C**: the cloud `activity` table holds two
`device.rename` rows at 17:11:05Z on 11-03, by "zz probe person", one
under the machine name "zz test machine". They are `_dev/devicename.html`
renaming this computer and putting it back. It did put it back:
`prefs/device@desktop-4h65ai7-d565.json` says "Bluebarry" (its `by` field
says "zz probe person"). The rows reached the lab's shared history for
the reason C describes. No code changed. B, C and the double-pool note
stand as pass 6 left them.

Builds: Bluebarry ran `2026.11.03.2` (`5acf4b4f`), so it has restarted
since pass 9 and runs passes 4–8's fixes. `2026.11.03.1` is committed and on
`origin/master`, so the other machines get them on their next pull.
Strawbarry still ran `2026.11.02.1` (`b6232acc`) on 11-02.

Next pass: Bluebarry's 11-04, then `git fetch` (Strawbarry's 11-03), then
the cloud `errors` table from `2026-11-04T13:50Z`.

## Pass 9: 2026-11-03 (morning, scheduled), 11-02 16:40 to 11-03 07:50

Nothing new. Bluebarry's 11-02 report: 0 faults, 83 actions, 2 left out
(the Errors panel's own "Test error" at 17:03 and 17:06, `selftest`,
`test: true`). It has no 11-03 shard yet. `git fetch` brought nothing new
(`origin/master` is still `b6232acc`, Rain, 11-02 15:02, whose Strawbarry
reports pass 8 read). The cloud `errors` table, read-only, has no row from
any other machine after Blackbarry's JWT fault at 16:54Z on 11-02, which
pass 8 fixed. The cloud `activity` table has nothing from any other
machine after 20:11Z, so nobody else has used Jarvis since. A new person
did use it earlier on 11-02: `akrempas@uvm.edu`, on a machine that calls
itself `ip0af550d3.int.uvm.edu` (a Mac's network name, so it may change).
Their first action in the cloud is at 15:08Z, with the welcome opening by
itself at boot. They did 25 actions and hit no faults. Jeremy's MacBook (13 actions) had no faults either. No code
changed. Open items B and C and the double-pool note stand as pass 6 left
them.

Builds: Bluebarry ran `2026.11.02.2` (`c134d1ed`) on 11-02, so **pass 8's
sync fix (`2026.11.02.3`) and `2026.11.02.4` still need a restart
there**. `.2`, `.3` and `.4` are all uncommitted, so no other machine has
them.

Next pass: Bluebarry's 11-03, then `git fetch`, then the cloud `errors`
table from `2026-11-03T12:50Z` (`machine=neq.Bluebarry`, no `detail`;
the column is `where_`, not `where`, and there is no `user`).

## Pass 8: 2026-11-02 (afternoon, by hand), 11-02 07:50 to 16:40

Covered: what had arrived since pass 7. From `origin/master` (fetched, not
pulled): Strawbarry's 10-30, 10-31 and 11-01 reports. On disk: Blackbarry's
10-29 to 11-01 reports (Isabella, `lcom549913-e62b`), and two raw shards
synced today, `10-30@Strawbarry` and `11-02@Blackbarry`.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 10-30 | Strawbarry (Rain) | 1 | `braces/decide` hold refusal, the one pass 6 traced to old code. Nothing new |
| 10-31, 11-01 | Strawbarry | 0 | 0 actions |
| 10-29 to 11-01 | Blackbarry | 0 | 259 actions on 10-29, none after |
| 11-02 | Blackbarry (Isabella) | 1 | `cloud.sync` "JWT issued at future". **Fixed**, below |

1. **"JWT issued at future" was blamed on the computer's clock.** The
   message told Isabella to set her clock, and `cloud_sync_once` paused
   automatic sync for ten minutes. But the key is an `sb_secret_` key:
   Jarvis signs nothing, and Supabase's gateway mints the JWT on its own
   clock. So PGRST303 is skew between Supabase's servers. Bluebarry, whose
   clock Windows keeps, had it five times (09-03, 09-04 twice, 09-05,
   10-07), always alone. Now `_cloud_skew` in `backend/app.py` makes it a
   brief failure: no `blocked`, the short backoff, and logged only if the
   next attempt fails too. The hint in `backend/cloud.py` `_explain` says
   what it is. 5 new checks in `tools/check_syncitems.py`, all pass.
   Needs a restart.

Builds: every other machine is still on `2026.10.27.1`. Nothing from
passes 4–8 has reached them, because none of it is committed.

Next pass: from 11-02 16:40. `git fetch`, then the cloud `errors` table
from `2026-11-02T21:40Z`. Also new this pass: the Thanksgiving theme
(`2026.11.02.3`, `web/js/thanksgiving.js`) switches every machine once in
November. A fault whose `where` or stack names `thanksgiving.js`, or a
"button did nothing" report, may be Sir Gobbles sitting on the button. That
is by design: he takes the click and shoos.

## Pass 7: 2026-11-02 (morning, scheduled), 11-01 08:00 to 11-02 07:50

Nothing new. Bluebarry's 11-01 report: 0 faults, 0 actions, 4 left out
(pass 6's own `rootcanal/pool-fit` hb-1 / harness-none probes, all
`test: true`); no 11-02 shard yet. `git fetch` brought nothing
(`origin/master` still `137b5e73`). The cloud `errors` table, read-only,
has no row from any other machine after 10-30 21:58Z, and the cloud
`activity` table has only Strawbarry's 4 actions from 10-30 evening, so
nobody else has used Jarvis since: the weekend proves nothing. No code
changed. Open items B, C and the double-pool note stand as pass 6 left
them.

Builds: Bluebarry's Jarvis still ran `2026.10.28.2` on 11-01. **Passes
4, 5 and 6 (`2026.10.30.1`, `2026.10.31.1`, `2026.11.01.1`) all still
wait on a restart there**, and the last two are still uncommitted.

Next pass: Bluebarry's 11-02, then `git fetch`, then the cloud `errors`
table from `2026-10-30T22:00Z` (`machine=neq.Bluebarry`, no `detail`).

## Pass 6: 2026-11-01 (morning, scheduled), 10-30 afternoon to 11-01 08:00

Covered: Bluebarry's 10-31 report, shard and activity log, and its 11-01
shard so far. `git fetch` brought **nothing**: `origin/master` is still
`137b5e73` (Rain, 10-30 17:56), so no other machine has a 10-30 or 10-31
report here. Homebarry has never pushed a report by git. To fill the gap
I read the cloud, read-only, three queries: the `errors` table for every
machine but Bluebarry from 10-30 15:40Z to 11-01 13:00Z, and the
`activity` table around the two faults below. Clocks: the cloud is UTC,
and local time has been EST (-05:00) since 11-01.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 10-30 | Homebarry (Shahriar) | 1 | pass 5's open **A**: `rootcanal/event` on opening a pool saved on Strawbarry. **Fixed** (1) |
| 10-30 | Strawbarry (Rain) | 1 | `braces/decide` hold refusal at 17:58, in the cloud only. The old code: **fixed in `2026.10.30.3`** |
| 10-31 | Bluebarry | 0 (6 test) | all pass 5's harness runs, `test: true` |
| 10-31 | everyone else | 0 | nothing in the cloud, no reports |
| 11-01 | Bluebarry | 0 (4 test) | this pass's harness run, `test: true` |

What changed (CHANGELOG `2026.11.01.1`):

1. **A saved Root Canal pool claimed every read was here.** Homebarry's
   activity in the cloud gave the lines pass 5 asked for:
   `rootcanal.pool_open` (artifact `789627824001` v2) at 14:19:18Z, and
   the refusal in the same second, before any click. Rain saved that
   pool on Strawbarry on 10-06, and its payload keeps Strawbarry's
   truth: all 9 members `here: true`, each with an `event_body` pinned
   to Strawbarry's read. `GET /api/rootcanal/pool/<id>` returned that
   payload unchanged. `memberHere` in `web/js/rootcanal.js` believed
   it, so `autoPick` asked for `adc84ab8c916`'s trace (read
   `b2c0380f768b`). Now `_rootcanal_saved_here` in `backend/app.py`
   recomputes `here`, `event_body` and `read_on` per member with the
   fit's own test (`ROOTCANAL.has_cached`), on copies. A member read
   elsewhere then takes the designed away path: it says where it was
   read and reads it here (`startEvRedo`). On Bluebarry the same pool
   has 2 of 9 members (`6a2ade1040d3`, `9b801cb6e235`) read only on
   Strawbarry, so the fault was waiting here too.
   `tools/check_rootcanal_saved_here.py`: 6 of 11 fail with the call
   taken out, 11 ok with it in. `rootcanalpool` (294) and
   `rootcanalswitch` (9) still pass. Both stub the saved-pool route, so
   neither one tests the fix itself.
2. **Strawbarry `braces/decide`** (set `br598faf68f9`, PTEN M2 s8, Lock):
   "This stamp is in a group this alignment holds where it is". The
   message ends "...not moved or relabelled here.", without the
   "unless the call is sent with `override`" that `81ac8c14`
   (`2026.10.30.3`, 15:16 that day) added along with the override. So
   Strawbarry's server was older than the fix; Rain had only pulled at
   17:56. Rain's commit 13 s later went through (2 moved, v3). No change.

Open:

- **B. Harness seeds in the shared bank.** Unchanged from pass 5, still
  the user's decision.
- **C. A harness's actions are logged as the person's.** The 10-31
  report's "84 actions" are all pass 5's harness run (08:56 to 09:02):
  56 `error.resolve` (`bounce.html` resolving its own faults), 20
  `mode.change` and 8 `link.scope`. They are credited to Shahriar Tafti
  with no test mark. `record_activity` in `backend/store.py` has no
  `test_origin` check, and `cloudsync` pushes the log to the cloud
  `activity` table, so they reach the lab's shared history, the tool
  feeds and Who. Dropping them at the door, or marking them and
  filtering in every reader, changes what the cloud holds. A harness may
  also assert on its own activity. So it is the user's call; the code
  is unchanged.
- The double-pool route (`/api/rootcanal/dpool/<id>`) also returns its
  payload as saved. No double pool has been saved on this machine, and
  its members are pools, not reads, so it was not checked.

Builds: Bluebarry's Jarvis still ran `2026.10.28.2` on 10-31. **Pass 4's
`2026.10.30.1`, pass 5's `2026.10.31.1` and today's `2026.11.01.1` all
need a restart there.** The last two are uncommitted, so no other
machine has them. Homebarry ran `2026.10.26.2`; Strawbarry ran something
older than `2026.10.30.3` at 17:58 on 10-30.

Next pass: Bluebarry's 11-01 (everything up to 08:00 is this pass's
harness run, all `test: true`). Then `git fetch`. If other machines still
have pushed no reports, read the cloud `errors` table, read-only, from
`2026-11-01T13:00Z` (`machine=neq.Bluebarry`, no `detail` column).

## Pass 5: 2026-10-31 (morning, scheduled), 10-30

Covered: Bluebarry's 10-30 report and its shard (last write 12:16), and
two raw shards that arrived by cloud sync at 11:46 on 10-30, as pass 4
was finishing: `10-29@Strawbarry` (pass 4's four `rootcanal/fit`,
nothing new) and `10-30@Homebarry`, a new machine: Shahriar at home,
`C:\Users\info\Desktop\JeremyStats`. `git fetch` brought `137b5e73`
(Rain, 10-30 17:56), which holds curation, bank and Root Canal data and
**no new reports**. No machine but Bluebarry has a 10-30 report yet.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 10-30 | Bluebarry | 0 (2 listed) | `rootcanal/pool-fit` "The border hb-other is not on this machine" ×2 at 11:46 is `rootcanalborder.html` checking a refusal on purpose, filed as real. **Fixed** (1) |
| 10-30 | Bluebarry | 4 test | `joeexport/file` WinError 32 / 2 from the test client at 12:16. A real race. **Fixed** (3) |
| 10-30 | Homebarry (Shahriar) | 2 | `rootcanal/event` "This member's read is not on this machine": **open** (A). `dspca/plan` on "harness dupes": a harness seed in the shared bank, **the user's call** (B) |
| 10-29 | Strawbarry | 4 | pass 4's, already fixed in `2026.10.30.1` |

What changed (CHANGELOG `2026.10.31.1`):

1. **Harness faults filed as real.** `tools/harness_run.ps1` (new on
   10-30, the runner these passes use) started its server without
   `BARRY_HARNESS_SERVER`. `harness_run.py` always set it. So nothing that
   server filed was marked as a test's. Its deletions would also have
   written tombstones, though none were written: Bluebarry's tombstone
   file is unchanged since 10-23. It also ran the day-report loop. The
   referrer fallback could not catch it either: the app in a harness's
   iframe sends the frame's address, not `/_dev/`. Now the `.ps1` sets
   the flag, and `api()` in `web/js/core.js` sends `X-Barry-Test` from
   any frame a `/_dev/` page holds, which `_request_is_test` counts.
   Checked: today's two hb-other refusals from the fixed runner are
   `test: true`.
2. **`-Names a,b` ran nothing.** Under `powershell -File` the list
   arrives as one string, and `run_harnesses.py` matched it as one
   substring: "0 harness(es) ... nothing failing". It splits on commas
   now, and it refuses with the names when one matches nothing.
   **Distrust any multi-name `harness_run.ps1` result from before
   today.** Single names were fine.
3. **Tab 10's files raced.** Every `joeexport/file` request runs
   `manifest()`, which makes stale Prism zips, previews and legend files
   again in place through fixed names. `manifest()` now holds a lock.
   `tools/check_joeexport_race.py` gave 28 × WinError 32 without it and
   none with it.

Each check fails with its fix taken out and passes with it in:
`tools/check_testorigin.py` (1 fail with the header check out, 3 with
the runner fixes out; 10 ok),
`web/_dev/testorigin.html` (2 fail / 3 ok) and
`tools/check_joeexport_race.py` (1 fail / 5 ok). `rootcanalborder` (103)
and `bounce` (10) still pass, and `check_js.py` parses everything.

Open:

- **A. Homebarry `rootcanal/event`** (10-30 14:19, entry `adc84ab8c916`,
  pten m60 s1, `i` 366). Homebarry's traceback line numbers match
  `7728a9ca` (`2026.10.26.2`). That code builds a pooled member's click
  request only when it finds the read in its cache at fit time, and the
  click checks the same cache. The entry's gid is `s8d7f397b9708` in
  every shard. So either the browser sent a read for a member with no
  `event_body` (`memberHere` in `web/js/rootcanal.js` says "here" when a
  member carries neither `event_body`, `here` nor a candidate), or the
  read left the cache between fit and click. **Read Homebarry's 10-30
  report for the activity lines** before changing anything.
- **B. Harness seeds in the shared bank.** `GUI_logs/event_bank` holds
  229 `harness_*` files (about 80 sets) across 6 machine shards. `_note_deleted`
  deliberately writes no tombstone for project HARNESS. So a harness
  deleting its seed removes only that machine's copy, and the other
  machines' copies come back by git. Shahriar opened `bankdupes.html`'s
  "dupes seed" (`5360afb7c67c`, 10-22) in DS-PCA on Homebarry and got
  the "no registry id" refusal. Purging them, hiding HARNESS from the
  lists, or keeping seeds off git is the user's decision. Nothing was
  deleted.
- `GUI_logs/prefs/workbench@desktop-4h65ai7-d565.json` was rewritten at
  09:02:04 today, during the harness run. The live Jarvis (pid 3824) was
  also running and syncing. The write is the merged view of every
  machine's shard: no value newer than 10-30, only `updated`. It was
  left as it is. If it shows up again during a harness run, look at
  `bounce.html`, which does not stub `BARRY.prefs.set`.

Builds: Bluebarry's Jarvis has run since 10-28 16:59 on `2026.10.28.2`.
**Pass 4's `2026.10.30.1` and this pass need a restart there.**
`origin/master` now carries `2026.10.30.3`, so pass 4's fix has gone out;
today's is uncommitted. Homebarry ran `2026.10.26.2`.

Next pass: Bluebarry's 10-31 (everything in it up to 09:02 is this
pass's harness runs, all `test: true`), and 10-30 / 10-31 from
Strawbarry, Blackbarry, Avery and Homebarry off `origin/master`. Start
with Homebarry's 10-30 report, for A.

## Pass 4: 2026-10-30 (morning), 10-28 09:30 to 10-29

Covered: Bluebarry's 10-28 and 10-29 reports here, and from `origin/master`
(read with `git show`, not pulled) Strawbarry's 10-27, 10-28 and 10-29,
Avery's 10-26 and Blackbarry's (Isabella, `lcom549913-e62b`, new) 10-26,
10-27 and 10-28. No raw shards newer than 10-28 have synced here, so the
reports were all there was. **Reports from other machines arrive by git;
`git fetch` and read them off `origin/master`.**

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 10-27 | Strawbarry (Rain) | 4 | `braces/decide` "already accepted", pass 3's, **fixed** in `2026.10.28.1` |
| 10-28 | Bluebarry | 0 | 21 test faults |
| 10-28 | Strawbarry, Blackbarry | 0 | 1147 and 209 actions |
| 10-29 | Bluebarry | 0 | 0 actions |
| 10-29 | Strawbarry (Rain) | 4 | `rootcanal/fit` "has not been read at these settings", **fixed** |
| 10-26..28 | Avery, Blackbarry | 0 | |

1. **Root Canal: a finished read handed to the wrong set.** At 10:47:39 a
   read of entry `bfa98498290b` started; Rain then opened `41dd94702761`
   (pten m2 s3, its v3 `vk-b8455d7848f5`, 113 stamps, never read on
   Strawbarry). When the first read finished, `watch()` in
   `web/js/rootcanal.js` set `q.read` to its hash and fitted, so the fit
   asked for `41dd` over another recording's read: refused at 10:49:28
   and on each Recompute after. Rain pressed Read at 10:53:45 and it
   worked from there. `startRead` now records the set (`jobFor`), and a
   read that finishes under another set only refreshes the list and says
   so. The reading card names `jobFor`'s set. New
   `web/_dev/rootcanalswitch.html` fails 4 checks with the guard taken
   out and passes 9 with it in.

Builds: everyone else is on `2026.10.27.1`. **`origin/master` stops at
`2026.10.27.1`: 10.28.1 (Braces) and this pass's fix are not committed,
so no other machine has them yet.** A `braces/decide` "already accepted"
from a machine on `2026.10.27.1` is the old code.

Next pass: from 10-30. `git fetch` first and read the reports off origin.

## Pass 3: 2026-10-28 (morning), 10-26 to 10-28 09:30

Covered: the 10-26 reports from both machines and 10-27's from Bluebarry,
plus every raw shard. Strawbarry and DESKTOP-NR2H5O7 (Avery) had no 10-27
report yet; their raw shards arrived by sync on 10-28 09:24.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 10-26 | Bluebarry | 0 | 8 test faults (harness mode.bounce and braces/plan) |
| 10-26 | Strawbarry | 0 | 224 actions |
| 10-27 | Bluebarry | 0 | 19 test faults |
| 10-27 | Strawbarry (Rain) | 4 | `braces/decide` "already accepted as version 3", 4× in 20 s. **Fixed** |
| 10-27 | DESKTOP-NR2H5O7 (Avery) | 3 | the same `braces/decide` 2×, **fixed**. `ui/mode.bounce` none→panning in 5.5 s, a false alarm, **watcher fixed** |

1. **Braces/Lock keys after autobank.** `autoBank` commits once the last
   flagged stamp has its call, and the review stayed open with its answer
   buttons and keys live. Every key then hit `BracesSet.decide`, which
   refuses a committed set, and came back as a red toast. Now
   `accepted()` in `web/js/braces.js` stops `decide`, `vSay`, `vEnter`,
   `vGarbage`, `vDrop` and `vUndoAll`, and says so once per set. `vBar`
   shows "Banked as version N" in place of the answers. A section was
   added to `web/_dev/bracesenter.html`. The server's refusal is unchanged
   and still logs, so a `braces/decide` "already accepted" from a build at
   or after `2026.10.28.1` means some other path is still sending.
2. **mode.bounce false alarm.** Panning's `enter()` calls `exit()` (mode
   none), then `setMode('panning')` once the recording is open, 5.5 s
   later over the VACC. The click was on the first change, not the
   second. `noticeBounce` in `web/js/core.js` now records `byHand` on each
   change and skips X → none → X when the leaving was by hand. The real
   fault shape (into a mode, then out unasked) is still reported, and a
   check was added for it in `web/_dev/bounce.html`.
3. **`web/_dev/bounce.html` was broken in two ways.** Its counts read
   `/api/errors` without `tests=all`. Since 10-20 its own bounces are
   marked as tests and hidden, so "the bounce filed an error" could never
   pass. Its clean-up also resolved every bounce signature it could see,
   which, being hidden from its own, were only the real ones. (None was
   ever stored as resolved, so nothing was lost.) It now counts with
   `tests=all` and resolves only `test` records.

Pass 1's fixes are live on Bluebarry since build `2026.10.26.2` (10-27's
report). No Root Canal "Read it again", no scipy deadlock, and no sync
timeout since then, though there was little Root Canal use. Strawbarry
was still on `2026.10.23.6` on 10-26.

Next pass: Strawbarry's and Avery's 10-27 reports, then 10-28.

## Pass 2: 2026-10-26 (morning), 10-23 evening to 10-26 09:30

Nothing new. Covered: the 10-23, 10-24 and 10-25 reports on both machines,
and every raw shard in `GUI_logs/errors/`. The newest is still
10-23@desktop-4h65ai7-d565, last written 12:12.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 10-23 | Bluebarry | 0 | 26 test faults, the same ones pass 1 read. None after 12:12 |
| 10-23 | Strawbarry | 0 | 1091 actions, no faults |
| 10-24, 10-25 | both | 0 | **0 actions**: Jarvis was open but unused (weekend), so this proves nothing |
| 10-26 | both | 0 so far | No shard yet at 09:30 |

Builds the reports name: Bluebarry was still running `2026.10.23.6`
through 10-25, and Strawbarry `2026.10.23.5`. **Neither was running pass
1's fixes (`2026.10.23.7`) yet.** They reached master in `f2af2ca1`
(10-26 09:24). The first report that tests them is the first one whose
`build` line reads `2026.10.23.7` or later. Until then, a Root Canal "Read it
again", a scipy `_DeadlockError` or a lone sync timeout is the old code,
not a failed fix.

Next pass: start from 10-26's reports. Check their build lines first.

## Pass 1: 2026-10-23 (afternoon), everything since the reports began

The first pass since the reporter started (it first wrote 10-20's report on
10-21). Covered: every report in this folder, plus the raw shards for
10-20, 10-21, 10-22 and 10-23 on every machine.

| Day | Machine | Real faults | Verdict |
|---|---|---|---|
| 10-20 | Bluebarry | 10 listed | 9 are harness probes from before the `test` flag. **1 real**: Root Canal commit, fixed (below) |
| 10-21 | Bluebarry | 3 | joefigs scipy import deadlock x2, **fixed**. Supabase timeout x1, **made quiet** |
| 10-21 | Strawbarry | 1 | Supabase timeout in the same minute as Bluebarry's, **made quiet** |
| 10-22 | both | 0 | Bluebarry left out 64 test faults. Nothing real |
| 10-23 | Bluebarry | 0 so far | Shard read up to 12:12. All 26 faults are tests (Root Canal and Braces harnesses, mode.bounce). **No report for 10-23 yet**: it is written after 18:00 |

What changed (CHANGELOG `2026.10.23.7`):

1. **Root Canal commit refused with "read on file holds 431 ... this version
   has 243 ... Read it again"** (10-20 14:55, entry 46fd29a77cc7). The panel
   sends `read` = the read it opened, and after a commit the live set is the
   cleaned subset. `_rootcanal_setup` now falls back to the version's own
   read or a covering one. `api_rootcanal_commit` checks "already Root
   Canal's output" before setup, so the person gets the refusal that leads
   to the "Clean again anyway" dialog. Checks were added to
   `tools/check_rootcanal.py` (the old one never sent `read`, so it missed
   this). Result: 457 ok, 0 fail with `--no-real`.
2. **`_DeadlockError` on `scipy.spatial.distance`** (10-21 18:54 and
   18:56, `/api/arc/monolith/data/joefigs`). That route was already changed
   on 10-21 to read `figs.json` straight off the disk. The cause was still
   there, though: `backend/joe.py` was the only backend module importing
   scipy at module level. It now goes through `lazyimp`. `lazyimp` also
   does each library's first import under one lock, so two request threads
   can no longer race on it. Verified: importing `joe` no longer loads
   scipy, and 8 threads making a first call at once raise nothing.
3. **Supabase timeouts** (10-21 11:16, both machines in the same minute,
   and both recovered on the next pull). `cloud_sync_once` now logs a
   timeout or "cannot reach" only when the next attempt fails too. Other
   failures are still logged the first time. Checks were added to
   `tools/check_syncitems.py`, and all pass.

Not done, for the next pass:

- **Read 10-23's reports** once they exist (Bluebarry and Strawbarry,
  written after 18:00 on 10-23 or at the first start on 10-24). Today's
  shard was read only up to 12:12.
- `tools/check_joe.py` takes more than 10 minutes and was cut off at
  590 s. Before that it had one FAIL, "a copy whose size is not the
  recording tab 8 read". Run by hand on the same files with these changes,
  `python -m backend.joefigs pac` gave the right answer (15 rat-days, the
  right note). Another session was editing `joefigs.py` and `check_joe.py`
  at the same time, so the most likely cause is a half-written file. Run it
  again alone, in the background, before trusting it either way.
- Root Canal reached the same "not the same set" refusal on 10-23 with
  `from_version` set to a `br-`/`vk-` version. Those were harness runs
  flagged as tests, and fix 1 should cover them. If they come back without
  the test flag, look again.
