# Technical Debt Register

Each entry is a shortcut we took, or found, that costs us something every time we work near it. The register travels with every tag. When an entry is paid, move it to "Paid" with the pull request that fixed it.

Fix costs are story points, estimated by whoever wrote the entry. **TODO (team):** re-estimate them in planning poker.

## Open

### TD-01 — The log is never compacted
- **Shortcut:** every insert and delete appends a record forever; nothing removes obsolete records.
- **Where:** `storage.py`, `Storage.append()`; `bbdd.py`, `AlphabeticalDirectory.__init__()` (rebuilds by reading the whole log).
- **Why:** deliberate. E1 asked for an append-only log; compaction was planned for phase 2 (US-10).
- **Interest:** the log grows with every write, not with every string. One million writes of one word take 38.5 MB, and opening the database takes 2.6 s to rebuild the index (README, section 6).
- **Fix:** segments and merging with the generation rule, planned for E2. 8 points (US-10).

### TD-02 — An interrupted final write stops the database from opening
- **Shortcut:** a final line cut by a power failure is detected, but not repaired.
- **Where:** `storage.py`, `Storage.records()` and `Storage._parse_line()`.
- **Why:** deliberate. Repairing it safely needs care, so that a later append cannot make the damage worse; it was moved to US-09.
- **Interest:** after a crash, someone has to find the offset in the error message and truncate the file by hand before the database opens.
- **Fix:** at startup, truncate the log at the last complete record only when the damage is in the final line, and keep raising `ValueError` for damage anywhere else. 5 points (US-09).

### TD-03 — Writes are not forced to disk
- **Shortcut:** `append()` writes and closes the file, but never calls `os.fsync`.
- **Where:** `storage.py`, `Storage.append()`.
- **Why:** not considered in E1.
- **Interest:** after a power failure, a write that `insert()` already confirmed can be missing. Phase 2 needs `fsync` anyway for safe merges.
- **Fix:** flush and `os.fsync` after each append, or once per segment if that is too slow. 1 point.

### TD-04 — The file is opened again for every operation
- **Shortcut:** `append()` and `read()` open and close the file on every call, and `close()` does nothing.
- **Where:** `storage.py`, `Storage.append()` and `Storage.read()`; `bbdd.py`, `AlphabeticalDirectory.close()`.
- **Why:** it was the simplest way to never leave a file open.
- **Interest:** every write pays an open and a close. One million writes took 90 s in the experiment.
- **Fix:** keep the active file open and close it in `close()`. With segments, keep only the active segment open. 2 points.

### TD-05 — The class name describes code that no longer exists
- **Shortcut:** the public class is still called `AlphabeticalDirectory`, from the 26-bucket version.
- **Where:** `bbdd.py`, and every test that imports it.
- **Why:** renaming it during the integration would have touched every test at once.
- **Interest:** it misleads readers; our professor already asked about it in issue #20.
- **Fix:** rename it (for example, `Database`) in one pull request together with the tests and the README. 1 point.

### TD-06 — The sequential mode repeats the same scan three times
- **Shortcut:** with `use_index=False`, `insert`, `search` and `delete` each walk `storage.records()` with their own copy of the loop.
- **Where:** `bbdd.py`, `insert()`, `search()` and `delete()`.
- **Why:** copied from one method to the next during the integration.
- **Interest:** with segments, all three loops must change in the same way, and a fix in one can be forgotten in the others.
- **Fix:** one helper that returns the active strings and their offsets, used by the three methods. 1 point.

### TD-07 — Search features nobody asked for
- **Shortcut:** the team added case- and accent-insensitive search, with its own normalization, without a client requirement.
- **Where:** `hash_index.py`, `normalize()` and the variant dictionary in `HashIndex`; `bbdd.py`, `search()`.
- **Why:** it seemed easier to use.
- **Interest:** every change to the index has to keep the two levels of the dictionary, and the tests for it. The professor questioned it in issue #20.
- **Fix:** decide in issue #20 whether to keep it. If not, the index becomes a plain dictionary from string to offset. 2 points.

### TD-10 — The whole index is rebuilt after every merge
- **Shortcut:** when `SegmentedStorage.merge()` merges segments, `bbdd.py` rebuilds the index by reading every segment again, instead of updating only the offsets that moved.
- **Where:** `bbdd.py`, after each write (planned in `TASKS.md`, task L1).
- **Why:** deliberate, to deliver E2 on time: a merge moves records, and a full rebuild is the simplest correct way to follow them.
- **Interest:** the write that triggers a merge pays a full rebuild, which grows with the size of the database (2.6 s for 38.5 MB in the E1 experiment, although merged segments are much smaller).
- **Fix:** have `merge()` return the new offset of each live record, and update only those entries in the index. 3 points.

### TD-11 — Sorted segments are never merged
- **Shortcut:** `SortedStore` writes a new sorted segment at every flush and never merges them.
- **Where:** `sorted_segments.py`, `SortedStore.flush()`.
- **Why:** deliberate. It is the optional part of S10, kept small so that it does not compete with the mandatory E2 work.
- **Interest:** segments pile up, and a lookup for a missing word, or one written long ago, checks every segment from newest to oldest. Obsolete words and deletion markers stay on disk.
- **Fix:** merge two sorted segments in one pass, comparing the current word of each (S10, slide 19), keeping the newer entry for a repeated word and following the same tombstone rule as `merge.py`. 3 points.

## Paid

### TD-08 — Two documents track the same status
- **Paid by:** the pull request that rewrote `TASKS.md` for phase 2. The status now lives only in `README.md`; `TASKS.md` keeps the work split, the interfaces and the team decisions.

### TD-09 — Leftover entry point
- **Paid by:** PR #21, which replaced the `print("Word deleted.")` block with the `argparse` command-line interface. The merge left lines from the old `delete()` at the end of `main()`; removing them is part of `TASKS.md`, task L1.
