"""
store.py -- The GUI_logs store: everything Jarvis remembers, on disk, in git.

Layout -- and every path in it is chosen so that **no two machines ever write
the same file**, which is what makes a git conflict impossible rather than
merely unlikely. See shards.py for the mechanism.

    GUI_logs/
      README.md
      runs/YYYY-MM-DD/<runid>.json         written once, by its own machine
      sessions/<identity>@<machine>.json   bad channels, notes, paths, gid
      presets/filters@<machine>.json       named filter presets
      presets/imports@<machine>.json       event-import presets
      presets/layouts@<machine>.json       saved figure layouts
      prefs/workbench@<machine>.json       theme, favourites, where-was-I
      errors/YYYY-MM-DD@<machine>.jsonl    one error per line
      activity/YYYY-MM-DD@<machine>.jsonl  one action per line
      .cache/index.json                    derived; git ignores it

Records that can be edited are split per machine and compiled on read.
Append-only logs get the machine in the filename instead, because two people
appending to one file is the oldest conflict there is. And the pooled index is
derived from all of the above, so it is a local cache rather than something to
track -- a regenerated roll-up in git conflicts on literally every pull.

Nothing here ever commits or pushes. It writes files; you commit them.
"""
from __future__ import annotations

import getpass
import json
import os
import platform
import time
import shutil
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime, timezone

from . import shards

_LOCK = threading.RLock()

SCHEMA = 1

# How each field of a record is compiled when two machines disagree.
# Anything unlisted is last-writer-wins, which is right for a field that
# holds one person's decision.
SESSION_SPEC = {
    # Birth facts. The global id must never flip, or every attachment keyed
    # on it comes loose, so the earliest one minted wins for good.
    "gid": shards.FIRST,
    "created": shards.FIRST,
    # Each machine knows a different mount and none of them is wrong.
    "paths": shards.UNION,
    # One key per machine, written only by that machine.
    "seen": shards.MAPLWW,
    "bookmarks": shards.BYID,
    # Which probe each block of sixty-four channels is. Merged per bank, so
    # somebody labelling the cortex bank on the rig and somebody labelling
    # the hippocampus bank on a laptop both keep their work -- under LWW the
    # second write would carry the first one's bank back to unlabelled.
    "channel_banks": shards.BYID,
}

PRESET_SPEC = {"presets": shards.BYID}

PREFS_BASE = "workbench"
PREFS_SPEC = {
    # Favourited scripts are about the work, so everyone's picks add up --
    # and un-favouriting still removes, because UNION carries tombstones.
    "fav_scripts": shards.UNION,
    # Named collections of results: merged per collection.
    "result_collections": shards.BYID,
    # Already a map keyed by hostname, which is the same idea one level down;
    # merging it per key means each machine only ever changes its own entry.
    "themes": shards.MAPLWW,
    # VACC Mode, keyed by hostname for the same reason and with the same
    # consequence if it is left out: anything not named here is LWW, so the
    # rig turning the mode off would replace the whole map and the laptop's
    # entry would vanish on its next pull.
    "vacc": shards.MAPLWW,
    # Whether the name is shown (web/js/jarvis.js), keyed by hostname for the
    # same reason again -- and start.py reads it to keep the name out of the
    # terminal on a machine where it is hidden.
    "jarvis": shards.MAPLWW,
    # Root Canal's archived borders (2026-10-19): {artifact id: {at}}.
    # Merged per border, so two people archiving different ones both keep
    # theirs, and putting one back (a removed key) wins over an older
    # archive of it. A preference rather than a field on the artifact,
    # because putting one back has to sync too, and an artifact's soft
    # delete only ever travels one way.
    "rootcanal_border_archive": shards.MAPLWW,
    # Root Canal's archived workflows (2026-11-05), the same way.
    "rootcanal_workflow_archive": shards.MAPLWW,
    # A workflow moved to another folder on the page (2026-11-11):
    # {workflow artifact id: "Snap/10%"}, over the folder it was saved in.
    "rootcanal_workflow_in": shards.MAPLWW,
    # Root Canal's folders for saved pools and pools of pools (2026-10-20):
    # the folders, {id: {name, at, by, gone}}, and which folder each pool is
    # in, {pool id: folder id or ""}. Merged per key for the same reason as
    # the archive: two people filing different pools both keep theirs, and
    # renaming one folder does not undo somebody else's new one.
    "rootcanal_pool_folders": shards.MAPLWW,
    "rootcanal_pool_in": shards.MAPLWW,
    # Root Canal's archived saved pools (and pools of pools) and saved
    # singles (2026-11-06): {artifact id: {at, by}}, the borders' way. An
    # archived folder is `archived: true` on its own record in
    # rootcanal_pool_folders, which is merged per folder already.
    "rootcanal_pool_archive": shards.MAPLWW,
    "rootcanal_single_archive": shards.MAPLWW,
    # X-ray Many (2026-11-07), each merged per id for the same reason: the
    # folders {fid: {name, at, by, source, archived?}}, the box drawn on
    # each recording {"<fid>|<gid>": {sel_lo, sel_hi, t_lo_ms, t_hi_ms,
    # at, by}}, and each folder's global parameters {fid: {method, ...}}.
    # Two people drawing boxes on different recordings both keep theirs.
    "dspca_many_folders": shards.MAPLWW,
    "dspca_many_boxes": shards.MAPLWW,
    "dspca_many_params": shards.MAPLWW,
    # The Extraction Room (2026-11-10): each PTEN mouse's %KO, by mouse key.
    "extraction_ko": shards.MAPLWW,
    # ... and which recordings have DS1 and DS2 swapped by hand.
    "extraction_flip": shards.MAPLWW,
    # ... and which are separable, or not, by a person's call.
    "extraction_sep": shards.MAPLWW,
    # How a recording's DS1 and DS2 are split, by hand (2026-11-11):
    # {room|folder|gid: {method, cut, by, at}}.
    "extraction_split": shards.MAPLWW,
}

# Settings that describe this screen rather than this project. Merging them
# would mean a colleague's push changes what is in front of you, which is a
# bug however tidy the diff looks -- and half of them are absolute paths that
# do not exist on the other machine anyway. Stored per machine like everything
# else, and simply read from your own shard.
PREFS_LOCAL = ("theme", "density", "panes", "last_view", "last_session",
               # How wide somebody likes the curation window. About this
               # screen and this pair of eyes, not about the project.
               "curate_span",
               # And Braces' trace view, the same way (2026-10-13).
               "braces_span",
               # And Spotter's and Panning's (2026-10-19).
               "spotter_span", "panning_span",
               "chrome", "fullscreen", "zoom",
               "recent_scripts", "recent_bookmarks", "pipeline_folders",
               "scratch_draft",
               # The VACC sign-in this machine's app has already greeted
               # (2026-10-20): a newer `signed_in_at` in .vacc.json -- a
               # sign-in done in Setup -- turns VACC Mode on once.
               "vacc_signed_ack",
               # Motion: "lively" (default) or "calm" (2026-10-20).
               "motion",
               # Jarvis Light, "on" or "off" (2026-10-21): a speed setting
               # for a slower computer, so about this machine and nobody
               # else's (web/js/lite.js). The server reads it too, to halve
               # its cache budget (backend/membudget.py).
               "lite",
               # Support panel preferences (2026-10-22). They were shared by
               # every machine, so whoever changed theirs last changed
               # everyone's; one person's travels to another now as a
               # preset they copy (presets kind 'support_panels').
               "support_panels",
               # This screen's Xplorefinder: the channel column folded or
               # not, the overview strip in the main and support windows,
               # and how faint Faded marks are (2026-10-21/22).
               "xf_chan_column", "xf_overview_main", "xf_overview_aid",
               "marks_fade")

TRIAGE_SPEC = {"marks": shards.MAPLWW}
TRIAGE_BASE = "resolved"


class Store:
    def __init__(self, root, auto_stage=False):
        self.root = os.path.abspath(root)
        self.auto_stage = auto_stage
        # Set by whoever constructs the Profile -- it needs a Store, so the
        # two cannot both be built first. None means "no profile", which
        # provenance() handles by falling back to the git identity.
        self.profile = None
        # Set by the app: whether the request being served is a test's (the
        # test client, a harness page). record_error marks what it writes.
        self.test_origin = None
        self.dirs = {
            "runs": os.path.join(self.root, "runs"),
            "sessions": os.path.join(self.root, "sessions"),
            "presets": os.path.join(self.root, "presets"),
            "errors": os.path.join(self.root, "errors"),
            "activity": os.path.join(self.root, "activity"),
            "prefs": os.path.join(self.root, "prefs"),
            "cache": os.path.join(self.root, ".cache"),
        }
        # Everything editable, per machine, compiled on read.
        self.sessions = shards.Book(self.dirs["sessions"], SESSION_SPEC, self)
        self.presets = shards.Book(self.dirs["presets"], PRESET_SPEC, self)
        self.prefs = shards.Book(self.dirs["prefs"], PREFS_SPEC, self)
        self.triage = shards.Book(self.dirs["errors"], TRIAGE_SPEC, self)
        self.error_log = shards.DayLog(self.dirs["errors"], self)
        self.activity_log = shards.DayLog(self.dirs["activity"], self)
        # Runs are one small JSON file each, which merges cleanly in git but
        # means listing them is one open() per run. Cached in memory and
        # invalidated by the day folders' own mtimes, so a colleague's
        # `git pull` is picked up without anyone having to ask.
        self._runs = None
        self._runs_stamp = None
        self.ensure()

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------
    def ensure(self):
        for d in self.dirs.values():
            os.makedirs(d, exist_ok=True)
        readme = os.path.join(self.root, "README.md")
        if not os.path.exists(readme):
            _write_text(readme, _README)
        # Any file written before sharding becomes this machine's shard.
        # Done once, up front: both sides of a pull doing it produces "both
        # deleted the old file and each added their own", which git resolves
        # by itself, whereas one machine editing a file another has deleted
        # is exactly the conflict this whole design exists to avoid.
        for book in (self.sessions, self.presets, self.triage):
            book.absorb_legacy()
        self._rehome_unkeyed()
        self._absorb_legacy_prefs()
        self._absorb_legacy_logs()
        for kind, default in (("filters", _DEFAULT_FILTERS),
                              ("imports", _DEFAULT_IMPORTS),
                              ("layouts", {"presets": []})):
            # Built-in presets carry fixed ids, so every machine writing them
            # once still compiles to one set rather than N copies.
            if not self.presets.read(kind):
                self.presets.write(kind, dict(default))

    def _rehome_unkeyed(self):
        """Move a record out of the shared `unknown` file, onto its own id.

        Only ever one record can be in there -- that was the bug -- so this
        rescues whichever one is, and gets out of the way. Anything already
        keyed on its gid is left alone.
        """
        base = self.session_base("unknown")
        rec = self.sessions.read(base)
        if not rec:
            return None
        gid = rec.get("gid")
        if not gid:
            return None          # nothing better to call it
        target = self.session_base(gid)
        if self.sessions.read(target):
            self.sessions.erase(base)
            return target
        rec.pop("_sync", None)
        self.sessions.write(target, rec)
        self.sessions.erase(base)
        return target

    def _absorb_legacy_prefs(self):
        old = os.path.join(self.root, "preferences.json")
        if os.path.isfile(old):
            data = _read_json(old) or {}
            data.pop("updated", None)
            if data:
                cur = self.prefs.read(PREFS_BASE) or {}
                cur.update(data)
                self.prefs.write(PREFS_BASE, cur)
            try:
                os.remove(old)
            except OSError:
                pass
            self._stage(old)
        stale = os.path.join(self.root, "index.json")
        if os.path.isfile(stale):
            try:
                os.remove(stale)        # derived; it lives in .cache now
            except OSError:
                pass
            self._stage(stale)

    def _absorb_legacy_logs(self):
        """A day's log written before sharding becomes this machine's."""
        for d in (self.dirs["errors"], self.dirs["activity"]):
            for name in sorted(_listdir(d)):
                if not name.endswith(".jsonl") or shards.SIGIL in name:
                    continue
                day = name[:-len(".jsonl")]
                src = os.path.join(d, name)
                dst = os.path.join(d, "%s%s%s.jsonl"
                                   % (day, shards.SIGIL, shards.machine_id()))
                try:
                    with open(src, "r", encoding="utf-8") as fh:
                        body = fh.read()
                    with open(dst, "a", encoding="utf-8", newline="\n") as fh:
                        fh.write(body)
                    os.remove(src)
                except OSError:
                    continue
                self._stage(src)
                self._stage(dst)

    # ------------------------------------------------------------------
    # Provenance -- who/what/where, stamped on every record
    # ------------------------------------------------------------------
    # Set by app.py once the Device record is built. `None` means "not
    # wired up", and provenance falls back to the hostname -- which is what
    # a machine with no name has always done.
    device = None

    def provenance(self):
        """Who did this, and where.

        The profile wins when there is one. Before it existed this was the
        git identity falling back to the Windows account, which on a shared
        rig attributed every curation decision to a computer called
        "BarryLab" -- and there was no way to tell two people apart.

        Falls back to the old behaviour untouched, so a machine with no
        profile set behaves exactly as it did.
        """
        who = None
        email = None
        device = None
        if self.profile is not None:
            try:
                eff = self.profile.effective()
                who = eff.get("user")
                email = eff.get("email")
            except Exception:                        # noqa: BLE001
                who = None
        # What this COMPUTER is called, from the computer's own record --
        # not from whoever is using it. The two used to be one record, so
        # every path that saved a profile could rename the machine, and
        # several did: one computer ended up filing under five names while
        # two different computers were both set to the same one.
        if self.device is not None:
            try:
                device = (self.device.get(self.profile) or {}).get("name")
            except Exception:                        # noqa: BLE001
                device = None
        out = {
            "user": who or _git_user() or _os_user(),
            "machine": device or platform.node(),
            "os": platform.system(),
            "at": _now(),
        }
        if email:
            out["email"] = email
        # The real hostname stays available: "which computer was this on" is
        # a different question from "what does the lab call it".
        if device and device != platform.node():
            out["host"] = platform.node()
        # Which code did it.
        #
        # "Who made this figure and when" was answerable and "what was it made
        # with" was not, which is the half that matters six months later when
        # two figures of the same recording disagree and the question is
        # whether the detector changed in between. The version is the one in
        # the changelog -- the thing people actually say to each other -- and
        # the commit is what pins it, because BARRY ships continuously and a
        # version covers however many commits happened that day.
        ver, commit = _code_version()
        if ver:
            out["app_version"] = ver
        if commit:
            out["commit"] = commit
        return out

    # ------------------------------------------------------------------
    # Runs
    # ------------------------------------------------------------------
    def record_run(self, record):
        """Persist one script/stage run. Returns the stored record."""
        with _LOCK:
            rec = dict(record)
            rec.setdefault("id", uuid.uuid4().hex[:12])
            rec.setdefault("schema", SCHEMA)
            rec["provenance"] = self.provenance()
            day = rec["provenance"]["at"][:10]
            folder = os.path.join(self.dirs["runs"], day)
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, rec["id"] + ".json")
            _write_json(path, rec)
            self._stage(path)
            self._runs = None
            return rec

    def update_run(self, run_id, patch):
        """Fill in the outcome once a run finishes."""
        with _LOCK:
            path = self._find_run(run_id)
            if not path:
                return None
            rec = _read_json(path) or {}
            rec.update(patch)
            _write_json(path, rec)
            self._stage(path)
            self._runs = None
            return rec

    def _find_run(self, run_id):
        for day in sorted(_listdir(self.dirs["runs"]), reverse=True):
            p = os.path.join(self.dirs["runs"], day, run_id + ".json")
            if os.path.isfile(p):
                return p
        return None

    def _runs_fingerprint(self):
        """A stamp that changes whenever any run record does.

        Folder mtimes alone are not enough: on Windows, editing a file in
        place leaves its directory's mtime untouched, so a `git pull` that
        overwrote an existing record would have gone unnoticed. scandir hands
        back each entry's mtime from the same directory read, so covering
        every file costs one pass rather than one stat per file.
        """
        count = 0
        newest = 0
        total = 0
        base = self.dirs["runs"]
        for day in _listdir(base):
            try:
                with os.scandir(os.path.join(base, day)) as it:
                    for entry in it:
                        if not entry.name.endswith(".json"):
                            continue
                        try:
                            mt = entry.stat().st_mtime_ns
                        except OSError:
                            continue
                        count += 1
                        total += mt
                        if mt > newest:
                            newest = mt
            except OSError:
                continue
        return (count, newest, total)

    def all_runs(self):
        """Every run record, newest first, read from disk at most once per
        change. Both the history view and the results catalog want the whole
        list, and re-reading a few thousand small files for each request is
        the one thing that would make this store feel slow with a year of
        work in it."""
        stamp = self._runs_fingerprint()
        if self._runs is not None and stamp == self._runs_stamp:
            return self._runs

        out = []
        for day in sorted(_listdir(self.dirs["runs"]), reverse=True):
            folder = os.path.join(self.dirs["runs"], day)
            for name in sorted(_listdir(folder), reverse=True):
                if not name.endswith(".json"):
                    continue
                rec = _read_json(os.path.join(folder, name))
                if rec:
                    out.append(rec)
        # Sorted by when each run actually happened, not by filename. The
        # names are random ids, so ordering by them put a day's runs in an
        # arbitrary order -- close enough to look right at a glance and
        # wrong whenever it mattered.
        out.sort(key=_run_time, reverse=True)
        self._runs = out
        self._runs_stamp = stamp
        return out

    def list_runs(self, limit=400, session_key=None, script=None, status=None):
        out = []
        for rec in self.all_runs():
            if session_key and rec.get("session", {}).get("key") != session_key:
                continue
            if script and script not in (rec.get("script") or ""):
                continue
            if status and rec.get("status") != status:
                continue
            out.append(rec)
            if len(out) >= limit:
                break
        return out

    def get_run(self, run_id):
        path = self._find_run(run_id)
        return _read_json(path) if path else None

    # ------------------------------------------------------------------
    # Sessions (bad channels, notes, remembered event files)
    # ------------------------------------------------------------------
    def session_base(self, key):
        return shards.safe_base(key)

    def session_path(self, key):
        """This machine's shard for a session. Deliberately not "the file":
        there is no such thing any more, and code that wants the record should
        ask get_session for the compiled one."""
        return self.sessions.mine(self.session_base(key))

    def get_session(self, identity):
        """Look up a stored session record, matching across machines.

        The permanent id is tried first when the caller has one. It is the
        only identifier that is guaranteed to work: a recording whose folder
        name says neither mouse nor session has no derived key at all, and
        ids.match cannot recognise it -- so an update would find nothing,
        build a fresh record from the identity alone, and quietly drop every
        field the patch did not mention. That is how two recordings lost
        their project, their id and each other.
        """
        from . import ids
        gid = identity.get("gid")
        if gid:
            rec = self.sessions.read(self.session_base(gid))
            if rec and rec.get("gid") in (gid, None):
                return rec, "gid"
            for cand in self.all_sessions():
                if cand.get("gid") == gid:
                    return cand, "gid"
        key = identity.get("key")
        if key:
            rec = self.sessions.read(self.session_base(key))
            if rec:
                return rec, "exact"
        stored = self.all_sessions()
        rec, how = ids.match(identity, stored)
        return rec, how

    def all_sessions(self):
        return self.sessions.all()

    def upsert_session(self, identity, patch):
        """Create or update the record for a session, merging `patch`."""
        with _LOCK:
            existing, _how = self.get_session(identity)
            rec = existing or {
                "schema": SCHEMA,
                "key": identity.get("key"),
                "loose_key": identity.get("loose_key"),
                "mouse": identity.get("mouse"),
                "session": identity.get("session"),
                "group": identity.get("group"),
                "start": identity.get("start"),
                "label": identity.get("label"),
                "created": self.provenance(),
                "paths": [],
            }
            # Remember every path this session has been seen at, so a colleague
            # on another mount can still tell it is the same recording.
            #
            # Except a folder of headers only. Whatever brought it here --
            # a scan, an open, a cluster find -- it is not a copy of this
            # recording, and once on record it gets opened, sent to the
            # cluster and judged in its place: five real recordings were
            # retired as "no data in the folder" that way (2026-11-04).
            # Looked at only when the path is new to the record, so the
            # cost is one listing per new path, not per write.
            path = identity.get("path")
            if path and path not in rec.get("paths", []) \
                    and not _header_only(path):
                rec.setdefault("paths", []).append(path)
            rec.update(patch)
            rec["updated"] = self.provenance()
            if not rec.get("key"):
                rec["key"] = identity.get("key")
            # What a DEWEY recording is called out loud. Derived from the
            # path and deterministic, so filling a blank cannot disagree with
            # anything -- but only ever a blank, because a record that
            # predates the DEWEY rule has these missing rather than wrong.
            for field in ("phase", "phase_n", "run", "repeat"):
                if rec.get(field) is None and identity.get(field) is not None:
                    rec[field] = identity.get(field)
            # A record with no permanent id cannot be reached by anything:
            # every by-gid route answers 404, nothing can be attached to it,
            # and it files itself under the shared `unknown` shard below.
            #
            # `Registry.ensure` and `_durable_patch` both mint one, so
            # opening a recording or scanning for it is covered -- but three
            # routes write through here directly (a note, a bad channel
            # list, a saved view state), and one of them created exactly
            # this: a record holding a note, no id, and no way to remove it.
            # The id belongs at the choke point.
            if not rec.get("gid"):
                rec["gid"] = identity.get("gid") or new_gid()
            # The permanent id is the last resort, not the string
            # "unknown": every recording Jarvis cannot derive a key for would
            # otherwise share one filename and overwrite the one before it.
            # Three real recordings went through that file before anyone
            # noticed, and the only reason two survived is that they had
            # already been pushed to the shared copy.
            #
            # With an id minted above, "unknown" is now unreachable -- it is
            # left in as the belt to the braces, and because a fallback that
            # cannot be hit costs nothing while a missing one costs a file
            # that overwrites itself.
            base = self.session_base(
                rec.get("key") or identity.get("loose_key")
                or rec.get("gid") or identity.get("gid") or "unknown")
            return self.sessions.write(base, rec)

    def set_bad_channels(self, identity, bad, note=None):
        """`bad` is a list of CSC channel NUMBERS (not row indices).

        Channel numbers are used deliberately: row indices shift the moment
        a channel file goes missing, but CSC14 is always CSC14.
        """
        patch = {"bad_channels": sorted({int(b) for b in bad})}
        if note is not None:
            patch["bad_channels_note"] = note
        return self.upsert_session(identity, patch)

    def change_bad_channels(self, identity, add=(), remove=(), note=None):
        """Mark some channels bad and clear others, against what is SAVED.

        `set_bad_channels` takes the whole list, and every caller builds that
        list from its own copy -- the one it read when the recording was
        opened. Two clicks a moment apart are two requests in flight, and
        whichever the server happens to take second wins: measured, the
        second of two near-simultaneous clicks was lost 7 times in 20. And a
        window that opened the recording before somebody marked a channel
        somewhere else wiped that mark the next time anything was clicked in
        it. A change applied here, under the lock, to the list on record
        cannot do either.
        """
        with _LOCK:
            existing, _how = self.get_session(identity)
            have = {int(b) for b in ((existing or {}).get("bad_channels")
                                     or [])}
            have |= {int(b) for b in add or ()}
            have -= {int(b) for b in remove or ()}
            return self.set_bad_channels(identity, have, note)

    # ------------------------------------------------------------------
    # Presets
    # ------------------------------------------------------------------
    def _preset_file(self, kind):
        return self.presets.mine(shards.safe_base(kind))

    def _preset_doc(self, kind):
        return self.presets.read(shards.safe_base(kind)) or {"presets": []}

    def get_presets(self, kind):
        out = self._preset_doc(kind).get("presets", [])
        # The built-in "IED" filter was written to every machine's presets
        # once; it is the P-spike filter now (2026-11-05). Renamed on the way
        # out, on a copy, so nothing stored changes.
        if kind == "filters":
            out = [dict(p, name="P-spike",
                        label=filter_label("P-spike", p.get("highpass"),
                                           p.get("lowpass"), p.get("notch")))
                   if (isinstance(p, dict) and p.get("builtin")
                       and p.get("id") == "ied" and p.get("name") == "IED")
                   else p for p in out]
        return out

    def save_preset(self, kind, preset):
        with _LOCK:
            items = self.get_presets(kind)
            preset = dict(preset)
            preset.setdefault("id", uuid.uuid4().hex[:8])
            preset["saved"] = self.provenance()
            if kind == "filters":
                preset["label"] = filter_label(
                    preset.get("name", "preset"), preset.get("highpass"),
                    preset.get("lowpass"), preset.get("notch"))
            # A support panel preset carries its owner in its id, so two
            # people who share a display name, or name two presets alike,
            # must not delete each other's (2026-10-22).
            if kind == "support_panels":
                items = [p for p in items if p.get("id") != preset["id"]]
            else:
                items = [p for p in items if p.get("id") != preset["id"]
                         and p.get("name") != preset.get("name")]
            items.append(preset)
            items.sort(key=lambda p: (p.get("name") or "").lower())
            doc = self._preset_doc(kind)
            doc["presets"] = items
            self.presets.write(shards.safe_base(kind), doc)
            return preset

    def delete_preset(self, kind, preset_id):
        with _LOCK:
            doc = self._preset_doc(kind)
            doc["presets"] = [p for p in doc.get("presets", [])
                              if p.get("id") != preset_id]
            self.presets.write(shards.safe_base(kind), doc)
            return doc["presets"]

    # ------------------------------------------------------------------
    # Errors
    # ------------------------------------------------------------------
    def record_error(self, where, message, detail=None, context=None,
                     test=False):
        """Append one error to this machine's log for today.

        JSONL because it is append-only, and one file per machine per day
        because two people appending to a shared day file is the single most
        reliable way to produce a merge conflict.

        `test` marks a fault a test made on purpose. A harness server's are
        all marked (tools/harness_run.py sets BARRY_HARNESS_SERVER), and so
        is anything written while serving a test's request (`test_origin`,
        set by the app: Flask's test client, a web/_dev page). They are
        kept, but the Errors view and its badge leave them out unless asked:
        on 2026-10-20 the badge read 5,233, and a third of that was harness
        pages failing on purpose.
        """
        rec = {
            "id": uuid.uuid4().hex[:12],
            "at": _now(),
            "where": where,
            "message": str(message),
            "detail": detail,
            "context": context or {},
            # Through provenance(), not straight to the git identity: the
            # profile is what says who this is, and an error credited to a
            # computer is no use when two people share a rig.
            "machine": self.provenance().get("machine") or platform.node(),
            "shard": shards.machine_id(),
            "user": self.provenance().get("user"),
        }
        if not test and self.test_origin is not None:
            try:
                test = bool(self.test_origin())
            except Exception:      # noqa: BLE001
                test = False
        if test or os.environ.get("BARRY_HARNESS_SERVER"):
            rec["test"] = True
        try:
            self.error_log.append([rec])
        except Exception:          # noqa: BLE001
            pass                   # never let logging an error raise another
        return rec

    def list_errors(self, limit=300, day=None, keep=None):
        """Newest first. `keep` filters before the limit counts."""
        return self.error_log.read(limit=limit, day=day, keep=keep)

    def error_days(self):
        return self.error_log.days()

    # ------------------------------------------------------------------
    # Pooled index
    # ------------------------------------------------------------------
    def index(self, max_age=30.0):
        """The pooled index, rebuilt only when the store has changed.

        /api/sync/status asks for this on every boot and after every export.
        Rebuilding from scratch each time meant re-reading every run and every
        error file for a number that had not moved.
        """
        stamp = (self._runs_fingerprint(),
                 tuple(sorted(_listdir(self.dirs["sessions"]))),
                 tuple(sorted(_listdir(self.dirs["errors"]))))
        cached = getattr(self, "_index_cache", None)
        if cached and cached["stamp"] == stamp and \
                time.time() - cached["at"] < max_age:
            return cached["index"]
        idx = self.rebuild_index()
        self._index_cache = {"stamp": stamp, "at": time.time(), "index": idx}
        return idx

    def rebuild_index(self):
        """Roll every per-file record into one summary for fast browsing."""
        with _LOCK:
            runs = self.all_runs()
            sessions = self.all_sessions()
            by_session = {}
            for r in runs:
                key = (r.get("session") or {}).get("key")
                if key:
                    by_session[key] = by_session.get(key, 0) + 1
            index = {
                "schema": SCHEMA,
                "generated": _now(),
                "counts": {
                    "runs": len(runs),
                    "sessions": len(sessions),
                    "errors": len(self.list_errors(limit=100000)),
                },
                "sessions": [
                    {
                        "key": s.get("key"),
                        "loose_key": s.get("loose_key"),
                        "label": s.get("label"),
                        "mouse": s.get("mouse"),
                        "session": s.get("session"),
                        "group": s.get("group"),
                        "start": s.get("start"),
                        "bad_channels": s.get("bad_channels", []),
                        "paths": s.get("paths", []),
                        "runs": by_session.get(s.get("key"), 0),
                    } for s in sessions
                ],
                "recent_runs": [
                    {
                        "id": r.get("id"), "script": r.get("script"),
                        "status": r.get("status"), "at": (r.get("provenance") or {}).get("at"),
                        "session": (r.get("session") or {}).get("label"),
                    } for r in runs[:100]
                ],
            }
            # Derived, so it is a cache and not a tracked file. A roll-up of
            # everything else, regenerated on every boot, is guaranteed to
            # differ between two clones -- tracking it would mean a conflict
            # on every single pull, over a file anyone can rebuild in a
            # second. .cache is in .gitignore.
            os.makedirs(self.dirs["cache"], exist_ok=True)
            _write_json(os.path.join(self.dirs["cache"], "index.json"), index)
            return index

    # ------------------------------------------------------------------
    # git
    # ------------------------------------------------------------------
    def _stage(self, path):
        if not self.auto_stage:
            return
        try:
            subprocess.run([git_exe(), "add", "--", path], cwd=self.root,
                           capture_output=True, timeout=15)
        except Exception:
            pass          # staging is a convenience, never a hard failure

    def git_status(self):
        """Summarize what is uncommitted under GUI_logs."""
        exe = git_exe()
        if exe is None:
            return {"ok": False, "missing": True, "error": GIT_MISSING}
        try:
            res = subprocess.run([exe, "status", "--porcelain", "--", "."],
                                 cwd=self.root, capture_output=True,
                                 text=True, timeout=20)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        if res.returncode != 0:
            return {"ok": False, "error": (res.stderr or "git failed").strip()}
        lines = [l for l in (res.stdout or "").splitlines() if l.strip()]
        return {
            "ok": True,
            "dirty": len(lines),
            "files": [l[3:] for l in lines[:200]],
            "root": self.root,
        }


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
GIT_MISSING = ("Jarvis cannot find git on this computer, so it cannot say "
               "what is uncommitted in GUI_logs. Records still reach the "
               "other computers through the shared database. To commit them "
               "as well, install Git for Windows, or use GitHub Desktop.")

_GIT_EXE = []


def git_exe():
    """The git to run, or None when this computer has none Jarvis can find.

    Not just "git": a computer that only has GitHub Desktop has a git, but
    not on PATH, and asking for "git" there answered "[WinError 2] The
    system cannot find the file specified" -- which the Sync panel showed as
    it was. So: PATH first, then where Git for Windows and GitHub Desktop
    put theirs. Looked up once; a git installed while Jarvis runs is found
    at the next start.
    """
    if _GIT_EXE:
        return _GIT_EXE[0]
    found = shutil.which("git")
    if not found and os.name == "nt":
        cands = []
        for env in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)",
                    "LOCALAPPDATA"):
            base = os.environ.get(env)
            if not base:
                continue
            cands.append(os.path.join(base, "Git", "cmd", "git.exe"))
            cands.append(os.path.join(base, "Programs", "Git", "cmd",
                                      "git.exe"))
        desk = os.path.join(os.environ.get("LOCALAPPDATA") or "",
                            "GitHubDesktop")
        try:
            apps = sorted((d for d in os.listdir(desk)
                           if d.startswith("app-")), reverse=True)
        except OSError:
            apps = []
        for d in apps:
            cands.append(os.path.join(desk, d, "resources", "app", "git",
                                      "cmd", "git.exe"))
        found = next((c for c in cands if os.path.isfile(c)), None)
    _GIT_EXE.append(found)
    return found


def new_gid():
    """A short, permanent name for a recording.

    The same shape `sessreg.new_gid` makes, and deliberately not derived from
    anything: a derived id is an id that changes when the thing it was
    derived from is corrected. Defined here rather than imported because
    `sessreg` imports this module, and the other direction would be a cycle.
    """
    return "s" + uuid.uuid4().hex[:12]


def _now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _os_user():
    try:
        return getpass.getuser()
    except Exception:
        return "unknown"


_CODE_VERSION_CACHE = {}


def _code_version():
    """(changelog version, short commit) for the code that is running.

    Cached for the life of the process, deliberately. Both are fixed the
    moment Python started -- editing the changelog does not change the code
    already imported -- and provenance() is called on every record written,
    so shelling out to git each time would put a subprocess in the path of
    every curation decision.

    Either half may be None: a fresh clone with no commits, or a copy handed
    over as a zip with no .git at all. A record that can only name one of
    them still says more than one that names neither.
    """
    if "v" in _CODE_VERSION_CACHE:
        return _CODE_VERSION_CACHE["v"]
    ver = commit = None
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        app = os.path.dirname(here)
        with open(os.path.join(app, "CHANGELOG.md"), "r",
                  encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("## "):
                    ver = line[3:].strip().split()[0].strip("-— ")
                    break
    except Exception:                                # noqa: BLE001
        ver = None
    try:
        res = subprocess.run([git_exe() or "git", "rev-parse", "--short",
                              "HEAD"],
                             cwd=os.path.dirname(os.path.dirname(
                                 os.path.abspath(__file__))),
                             capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            commit = (res.stdout or "").strip() or None
    except Exception:                                # noqa: BLE001
        commit = None
    _CODE_VERSION_CACHE["v"] = (ver, commit)
    return ver, commit


_GIT_USER_CACHE = {}


def _git_user():
    if "v" in _GIT_USER_CACHE:
        return _GIT_USER_CACHE["v"]
    val = None
    try:
        res = subprocess.run([git_exe() or "git", "config", "user.email"],
                             capture_output=True, text=True, timeout=10)
        if res.returncode == 0:
            val = (res.stdout or "").strip() or None
    except Exception:
        val = None
    _GIT_USER_CACHE["v"] = val
    return val


def _run_time(rec):
    """When a run happened, from whichever field carries it."""
    prov = rec.get("provenance") or {}
    for v in (prov.get("at"), rec.get("started"), rec.get("at"),
              rec.get("ended")):
        if v:
            return str(v)
    return ""


def _header_only(path):
    """`nlx.header_only_folder`, imported when first asked: nlx brings numpy,
    and this module is loaded by tools that never need it."""
    from . import nlx
    return nlx.header_only_folder(path)


def _listdir(path):
    try:
        return os.listdir(path)
    except OSError:
        return []


def _read_json(path):
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None


def _write_json(path, data):
    _write_text(path, json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n")


def _write_text(path, text):
    """Atomic write: a half-written JSON file in git would be worse than none."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def filter_label(name, hp, lp, notch):
    """'IED  1-70 Hz, notch 60' -- the numbers belong in the menu, not a tooltip."""
    hp, lp, notch = float(hp or 0), float(lp or 0), float(notch or 0)
    if not hp and not lp and not notch:
        return name + "  (no filtering)"
    if hp and lp:
        band = "%g-%g Hz" % (hp, lp)
    elif hp:
        band = ">%g Hz" % hp
    elif lp:
        band = "<%g Hz" % lp
    else:
        band = ""
    bits = [b for b in (band, ("notch %g" % notch) if notch else "") if b]
    return name + "  " + ", ".join(bits)


def _preset(pid, name, hp, lp, notch, note):
    return {"id": pid, "name": name, "highpass": hp, "lowpass": lp,
            "notch": notch, "builtin": True, "note": note,
            "label": filter_label(name, hp, lp, notch)}


_DEFAULT_FILTERS = {
    "presets": [
        _preset("none", "None", 0, 0, 0,
                "Raw signal, exactly as recorded"),
        _preset("lfp", "LFP", 0, 300, 0,
                "Wideband local field potential"),
        _preset("theta", "Theta", 4, 12, 0,
                "Hippocampal theta band"),
        _preset("spike", "Spikes", 300, 0, 0,
                "Unit/spike band"),
        _preset("ied", "P-spike", 1, 70, 60,
                "Interictal discharge band with line notch"),
        _preset("ripple", "Ripple", 120, 250, 0,
                "Sharp-wave ripple band"),
        _preset("ds", "Dentate spike", 5, 100, 60,
                "Toothy dentate-spike band"),
    ]
}

_DEFAULT_IMPORTS = {
    "presets": [
        {"id": "ets_mat", "name": "LLspikedetector ets.mat", "builtin": True,
         "kind": "mat", "units": "samples", "columns": {"start": 0, "end": 1},
         "note": "ets = [onset offset] in samples; ech gives channel participation"},
        {"id": "toothy_ds", "name": "Toothy DS_DF", "builtin": True,
         "kind": "csv", "units": "samples",
         "columns": {"start": "idx", "channel": "ch"},
         "filter": {"is_valid": 1},
         "note": "Toothy dentate-spike table; idx is a sample index"},
    ]
}

_README = """# GUI_logs

Everything Jarvis remembers, kept as plain JSON so it travels through git.

## The rule

**No two machines ever write the same file.**

That is what makes a merge conflict impossible here rather than merely
unlikely. A conflict requires two sides to have changed one file, and no file
in this folder has more than one possible author.

One file per session was already better than one shared log, but it only moved
the problem: two people both editing m1s2's bad channels still collided on
`sessions/m1s2.json`. So every record that can be **edited** is split again, by
machine:

    sessions/m1s2@z390-4f1a.json       what the Z390 knows about m1s2
    sessions/m1s2@lab-nlx-9c02.json    what the rig machine knows about m1s2

Git sees two unrelated files and brings both in. The merge happens on read, in
`backend/shards.py`, which is the right place for it -- only code knows that
two `paths` lists should be unioned while two `note` strings should not.

| Folder | What it holds |
|---|---|
| `runs/YYYY-MM-DD/` | One file per script or pipeline stage run. Written once by the machine that ran it, so it needs no machine tag. |
| `sessions/` | One file per recording **per machine**: bad channels, notes, the permanent id, and every path the recording has been seen at. |
| `mice/` | What is true about the animal rather than the recording -- group, genotype, whatever the lab invents. |
| `event_bank/` | Detected events, per entry per machine. |
| `curation/` | Curation sets: one decision per candidate, merged per candidate. |
| `layers/` | StrataScope layer sheets, merged per channel. |
| `storyboards/` | Decks. |
| `results/curation/` | Tags and notes on saved figures. |
| `presets/` | Named filter presets, event-import presets, figure layouts. |
| `prefs/` | Workbench preferences. Theme and pane sizes stay on the machine that set them; favourites and collections are shared. |
| `errors/`, `activity/` | One JSONL file per day **per machine**, one record per line. |
| `.cache/` | Derived roll-ups. Git ignores this: a file regenerated on every boot conflicts on every pull, and anyone can rebuild it in a second. |

## How the merge decides

Each shard records when that machine last changed each thing, and the compile
is per field:

- **last one wins** for anything that is one person's decision: a note, a
  label, a project.
- **earliest wins** for facts that must never move -- the permanent id, so two
  machines minting one for the same recording settle on the earlier rather
  than flipping forever.
- **union** for `paths`: every machine knows a different mount and none of
  them is wrong.
- **per key** for layer labels, curation decisions and mouse attributes, so
  two people working on the same recording from opposite ends both keep every
  call they made.

Deletions carry a stamp too, so removing something sticks instead of being
undone by an older shard that still lists it.

## Checking it

    python tools/conflict_check.py

It walks this folder and reports anything tracked by git that has no machine
tag. The sync chip in the app says the same thing. If you add a new kind of
record, that check is what tells you it was not sharded -- rather than the
first bad pull.

## Sync

Jarvis never commits or pushes on its own. It only writes files here.

    git add "_Jarvis/app/GUI_logs"
    git commit -m "session logs"
    git push

To pick up everyone else's, `git pull` -- new files appear and Jarvis reads
them on the next refresh.

## Session identity

Recordings are recognised by mouse number + session number + recording start
time, parsed from the folder names and the Neuralynx header. That key is
identical on every machine, so a bad channel marked on one computer is found
on the next, even though one mounts the data at `D:\\PTEN` and another at
`\\\\netfiles03.uvm.edu\\bigdata_jbarry`.

The key is how a recording is *recognised*; the permanent id in each record is
what work hangs off. Re-read a header or fix a folder name and the key can
change -- the id never does.
"""


# ==========================================================================
# Activity log, bookmarks and spike labels
#
# These are added to Store as bound methods below, keeping the class body
# above focused on the original four record types.
# ==========================================================================
def _activity_dir(self):
    return self.dirs["activity"]


def record_activity(self, entries):
    """Append UI/analysis actions to this machine's log for today.

    Deliberately high-volume -- every filter change, colormap pick, raster
    switch, event import and download -- so it is JSONL, appended in batches
    the client sends. One file per machine per day: an append-only log shared
    between two people conflicts on essentially every push, because both sides
    add lines in the same place and git has no way to know whose come first.
    """
    if isinstance(entries, dict):
        entries = [entries]
    if not entries:
        return 0
    prov = self.provenance()
    # When this server wrote the line, to the microsecond (2026-12-18). The
    # incremental cloud push (cloudsync.rows_activity) goes by this, not by
    # `at`. `at` is when the thing happened, and the page stamps it: a
    # sealed click-trail batch carries its first click, about a minute
    # before it is written. A push that started inside that minute moved its
    # cursor past `at`, so the line never went up. On 2026-12-17 one of
    # Bluebarry's three batches stayed behind. `prov["at"]` is cut to the
    # second, so it can also fall just behind a push that started earlier
    # in the same second.
    written = datetime.now(timezone.utc).isoformat()
    rows = []
    for e in entries:
        rows.append({
            "id": uuid.uuid4().hex[:10],
            "at": e.get("at") or prov["at"],
            "action": e.get("action") or "unknown",
            "detail": e.get("detail") or {},
            "session": e.get("session") or {},
            "view": e.get("view"),
            "user": prov["user"],
            "machine": prov["machine"],
            "shard": shards.machine_id(),
            "os": prov["os"],
            "written": written,
        })
    # One day per call: a batch that straddles midnight goes to both files.
    total = 0
    by_day = {}
    for r in rows:
        by_day.setdefault(str(r["at"])[:10], []).append(r)
    for _day, batch in sorted(by_day.items()):
        total += self.activity_log.append(batch)
    return total


def list_activity(self, limit=500, day=None, action=None, session_key=None,
                  trail=False):
    """`trail` keeps the sealed click/keystroke batches (backend/trail.py),
    which only the cloud push wants: to every reader they are noise."""
    def keep(rec):
        if not trail and rec.get("action") == "trail.sealed":
            return False
        if action and rec.get("action") != action:
            return False
        if session_key and (rec.get("session") or {}).get("key") != session_key:
            return False
        return True
    return self.activity_log.read(limit=limit, day=day, keep=keep)


def activity_days(self):
    return self.activity_log.days()


def get_bookmarks(self, identity):
    rec, _ = self.get_session(identity)
    return (rec or {}).get("bookmarks", [])


def save_bookmark(self, identity, bookmark):
    """A named point (or span) in a recording, remembered with the session."""
    with _LOCK:
        marks = list(self.get_bookmarks(identity))
        bm = dict(bookmark)
        bm.setdefault("id", uuid.uuid4().hex[:8])
        bm["saved"] = self.provenance()
        marks = [m for m in marks if m.get("id") != bm["id"]]
        marks.append(bm)
        marks.sort(key=lambda m: float(m.get("t", 0) or 0))
        self.upsert_session(identity, {"bookmarks": marks})
        return bm


def delete_bookmark(self, identity, bookmark_id):
    with _LOCK:
        marks = [m for m in self.get_bookmarks(identity) if m.get("id") != bookmark_id]
        self.upsert_session(identity, {"bookmarks": marks})
        return marks


def get_spike_labels(self, identity):
    """Committed threshold-detector output for a session."""
    rec, _ = self.get_session(identity)
    return (rec or {}).get("spike_labels", {"sets": []})


def save_spike_set(self, identity, spike_set):
    """Commit a detection run: its parameters plus the accepted times."""
    with _LOCK:
        store = dict(self.get_spike_labels(identity))
        sets = list(store.get("sets", []))
        s = dict(spike_set)
        s.setdefault("id", uuid.uuid4().hex[:8])
        s["committed"] = self.provenance()
        sets = [x for x in sets if x.get("id") != s["id"]]
        sets.append(s)
        self.upsert_session(identity, {"spike_labels": {"sets": sets}})
        return s


def delete_spike_set(self, identity, set_id):
    with _LOCK:
        store = dict(self.get_spike_labels(identity))
        sets = [x for x in store.get("sets", []) if x.get("id") != set_id]
        self.upsert_session(identity, {"spike_labels": {"sets": sets}})
        return sets


# ==========================================================================
# Workbench preferences -- small, shared, and synced like everything else
# ==========================================================================
# One file rather than one per setting: favourites, smart collections and
# "where was I" all live here, so a git pull brings the whole workbench over.
def _prefs_path(self):
    # Read-only callers (the screen-shaped local keys): the file holding
    # this machine's own view, which in the PI's practice layer is the
    # layer's copy once it has one (shards.Book.own_path).
    return self.prefs.own_path(PREFS_BASE)


def get_prefs(self):
    """Compiled preferences, with the screen-shaped ones kept local.

    Favourites, smart collections and named views are worth sharing: they are
    about the project. Theme, density and pane sizes are about the monitor in
    front of you, and merging those means a colleague's push silently
    restyles your workbench. So they are read from this machine's own shard
    and never taken from anyone else's.
    """
    merged = self.prefs.read(PREFS_BASE) or {}
    merged.pop("_sync", None)
    own = shards._read_json(self._prefs_path()) or {}
    for key in PREFS_LOCAL:
        merged.pop(key, None)
        if key in own and own[key] is not None:
            merged[key] = own[key]
    return merged


def set_prefs(self, patch, merge=None):
    """Shallow-merge a patch into preferences. A null value clears a key.

    `merge` is {key: {id: value or None}}: one id of a map-valued pref
    changed, put into the map as this server reads it now (2026-11-06).
    A page holds the prefs it loaded at boot and never reloads them, so a
    whole map from it lacks every id a colleague added since -- and the
    per-key stamps (shards.Book._stamp_keys) wrote each of those as
    "gone", which won everywhere: archiving one pool here un-archived
    theirs. Merged here, the ids the page did not touch go back exactly
    as read and keep their stamps; only the one it named is re-stamped.
    """
    for key, ids in (merge or {}).items():
        if not isinstance(ids, dict):
            raise ValueError("merge for %r is not a map of ids" % key)
    with _LOCK:
        rec = self.prefs.read(PREFS_BASE) or {}
        # This machine's own value for every local key the patch does not
        # set, at its own stamp -- not whichever machine wrote it last,
        # which writing the merged record back would copy into this file
        # and so spread the "local" pref after all (2026-10-22).
        own = shards._read_json(self._prefs_path()) or {}
        sync = rec.get("_sync") or {}
        was = sync.get("was") or {}
        fst = sync.get("fstamps") or {}
        own_at = own.get("_at") or {}
        for key in PREFS_LOCAL:
            if key in (patch or {}):
                continue
            if key in own:
                rec[key] = own[key]
                was[key] = shards._fingerprint(own[key])
                if own_at.get(key):
                    fst[key] = own_at[key]
            else:
                rec.pop(key, None)
                was.pop(key, None)
        if sync:
            sync["was"] = was
            sync["fstamps"] = fst
        for k, v in (patch or {}).items():
            if v is None:
                rec.pop(k, None)
            else:
                rec[k] = v
        # Per id, onto the map just read (2026-11-06). A copy, so the
        # record read() handed over is only changed where it is assigned.
        for key, ids in (merge or {}).items():
            got = rec.get(key)
            if got is not None and not isinstance(got, dict):
                raise ValueError("%r is not a map, so it cannot be merged "
                                 "by id" % key)
            cur = dict(got or {})
            for i, v in ids.items():
                if v is None:
                    cur.pop(str(i), None)
                else:
                    cur[str(i)] = v
            rec[key] = cur
        rec["updated"] = _now()
        self.prefs.write(PREFS_BASE, rec)
        return self.get_prefs()


# ==========================================================================
# Error triage
# ==========================================================================
# Errors themselves are append-only JSONL, so "resolved" is kept beside them
# keyed on the grouping signature -- one mark clears every past repeat and
# any future one that looks the same.
def _resolved_path(self):
    return self.triage.mine(TRIAGE_BASE)


def absorb_error(self, rec):
    """Write an error that happened on another machine.

    Into that machine's log for that day, not this machine's: the file name
    carries the machine, and an error is a record of what happened somewhere
    -- filing somebody else's under our own name would make the log lie.

    Returns False when we already hold that id, so a re-pull is free.
    """
    rid = (rec or {}).get("id")
    machine = (rec or {}).get("machine")
    if not rid or not machine:
        return False
    day = str(rec.get("at") or "")[:10] or _now()[:10]
    with _LOCK:
        for got in self.error_log.read(limit=100000, day=day) or []:
            if got.get("id") == rid:
                return False
        self.error_log.append([dict(rec, shard=machine)],
                              machine=machine)
    return True


def resolved_errors(self):
    return (self.triage.read(TRIAGE_BASE) or {}).get("marks") or {}


def resolve_error(self, signature, resolved=True, note=None):
    """Mark an error signature handled -- or un-mark it.

    Merged key by key, so two people triaging different errors on the same
    day both keep their marks instead of one overwriting the other.
    """
    with _LOCK:
        rec = self.triage.read(TRIAGE_BASE) or {"marks": {}}
        marks = rec.setdefault("marks", {})
        if resolved:
            marks[signature] = {"at": _now(),
                                "by": self.provenance().get("user"),
                                "machine": shards.machine_id(),
                                "note": note or ""}
        else:
            marks.pop(signature, None)
        self.triage.write(TRIAGE_BASE, rec)
        return self.resolved_errors()


for _fn in (record_activity, list_activity, activity_days,
            get_bookmarks, save_bookmark, delete_bookmark,
            get_spike_labels, save_spike_set, delete_spike_set,
            _prefs_path, get_prefs, set_prefs,
            _resolved_path, resolved_errors, resolve_error,
            absorb_error):
    setattr(Store, _fn.__name__, _fn)
