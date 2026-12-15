# Team Task Allocation — Phase 2 (E2)

**Repository:** https://github.com/luciasantamari/creatingADataBase  
**Delivery:** tag `v2.0.0`, created by release-please, on Tuesday, December 15, 2026  
**Team:** Miguel, Hugo, Lucía, Miguelchi

The E1 allocation is in this file at tag `v1.0`. The system requirements for phase 2 (1 MiB segments, offsets, generation rule, safe merge) are in `README.md`, section 7. This file only says who does what, in what order, and how the pieces connect.

**Status on December 15:** S1–S5, H1–H3, L1–L2, T1–T3 and O1–O6 are merged into `main`. L3 is the release of `v2.0.0`.

## 1. Who does what

| Person | Piece | Files |
|---|---|---|
| **Miguel** | Segments: closing at the maximum size, reading from closed segments, rebuilding the index in order. Then the optional part of S10: sorted segments with an in-memory table and a sparse index | `segments.py`, `test_segments.py`, `sorted_segments.py`, `test_sorted_segments.py` |
| **Hugo** | Merging: generation rule, range names, safe merge, cleanup at startup | `merge.py`, `test_merge.py`, then `SegmentedStorage.merge()` in `segments.py` |
| **Lucía** | Integration: `bbdd.py` uses `SegmentedStorage` and rebuilds the index after a merge; release-please | `bbdd.py`, `tests.py` (two size tests), `.github/workflows/release-please.yml` |
| **Miguelchi** | Tests and CI: tombstone regression test, end-to-end tests, `ruff` and `pytest-cov` in CI | `tests.py`, `.github/workflows/tests.yml` |

Everyone keeps the E1 tests green. No test is deleted or weakened to make CI pass; the only E1 tests that change are the two that measure the size of the single `data.log` file, which no longer exists as a file (task L2).

## 2. Tasks

### Miguel — Segments

- **S1.** `SegmentedStorage` in `segments.py`, with the same interface as `Storage`: `append(word, deleted=False)`, `read(offset)`, `records()` and `records_read`. Each segment is a `Storage` file; `storage.py` does not change.
- **S2.** Close the active segment after the write that makes it reach `max_segment_bytes`; the next write starts the next number. After a restart, continue in the last segment if it is single and not full.
- **S3.** Offsets: `(segment_number - 1) << 32 | local_offset`, using the first number of the segment's range. `read()` finds the segment from the offset, including merged ranges.
- **S4.** `records()` walks the segments from oldest to newest, so `HashIndex.rebuild()` rebuilds the index in order, unchanged.
- **S5.** `test_segments.py`: first offset is 0, a full segment is closed, reading from closed and active segments, write order across segments, reopening.

**Done when:** the tests in `test_segments.py` pass, and the E1 tests still pass.

### Hugo — Merging

- **H1.** `merge.py` with functions that work on a folder of segments, so they can be written and tested before `segments.py` is finished:
  - `generation(first, last)`: a range that covers 2ᵍ segments has generation g.
  - `merge_files(folder, older, newer, keep_tombstones)`: writes the last record of each string, in write order, to a temporary file, `fsync`s it and renames it with `os.replace` to `segment-<first>-<last>.log`; then deletes the two merged segments. A deletion marker is copied when `keep_tombstones` is true, and dropped with its string when it is false.
  - `cleanup(folder)`: at startup, deletes temporary files and any segment covered by a range.
- **H2.** After S1–S5 are merged: `SegmentedStorage.merge()` in `segments.py`. While the two newest closed segments have the same generation, merge them; `keep_tombstones` is false only if the merge includes the oldest segment. It returns `True` if it merged anything. Call `cleanup()` when the storage opens.
- **H3.** `test_merge.py`: the generation rule (closing segment 2 gives `1-2`, closing segment 4 gives `1-4`, closing segment 6 leaves `1-4` and gives `5-6`), the range names, the tombstone rule, and the cleanup.

**Done when:** after ten segments are closed, the folder holds only the ranges the generation rule predicts, and every live string is still readable.

### Lucía — Integration and release

- **L1.** `bbdd.py` uses `SegmentedStorage` instead of `Storage`, with a `max_segment_bytes` parameter (default 1 MiB). After every write, call `storage.merge()`; if it returns `True`, rebuild the index from `storage.records()`. If the lines left over from the old `delete()` are still at the end of `main()`, remove them.
- **L2.** Change the two tests in `tests.py` that read `data.log`'s file size (`test_duplicate_does_not_append`, `test_unicode_nfc_equivalence`) to add up the sizes of the segments in the folder. Their assertions stay the same.
- **L3.** release-please (S11, slides 30–31): the workflow file, the "Allow GitHub Actions to create and approve pull requests" setting, and an empty commit with `Release-As: 2.0.0`. Merge its release pull request with "Create a merge commit", not "Squash and merge".

**Done when:** the CLI and all E1 tests work with segments, and release-please has opened its release pull request.

### Miguelchi — Tests and CI

- **T1.** Tombstone regression test (S10, homework 02): insert a word, fill segments so that it is merged, delete it, force a merge that does not include the oldest segment, reopen the database, and check that the word is not found.
- **T2.** End-to-end tests through `AlphabeticalDirectory` with a tiny `max_segment_bytes`: insert, search, delete and restart across several segments and merges, in both the indexed and the sequential mode.
- **T3.** CI: add `ruff` (style) and `pytest-cov` (coverage) to `.github/workflows/tests.yml`, and add `test_segments.py`, `test_merge.py` and `test_sorted_segments.py` to the test command.

**Done when:** CI runs all the test files with style and coverage checks, and T1 fails if the tombstone rule is removed from `merge.py`.

### Miguel — Optional: sorted segments (S10)

S10 marks this part as optional, and warns that sorting changes the segment format. So it is built as a standalone module and never blocks E2: nothing that Hugo, Lucía or Miguelchi build depends on it.

- **O1.** ~~Decide how sorted segments coexist with the mandatory ones.~~ Decided: `SortedStore` in `sorted_segments.py` is a standalone module, not connected to `bbdd.py`, with exact search only.
- **O2.** In-memory table (memtable): each write goes first to `wal.log` (an E1 `Storage` file) and then to a dictionary. When the dictionary holds `max_entries` strings, it is written to disk as a segment sorted by string, and then `wal.log` is removed. On startup, `wal.log` is replayed into the dictionary.
- **O3.** Sparse index: for each sorted segment, keep in memory one string out of every `sparse_every` records, with its offset. A lookup jumps to the nearest earlier string with `bisect` and reads forward; `Storage.records()` takes a `start` offset for this.
- **O4.** Reads look in the memtable first, then in the sorted segments from newest to oldest.
- **O5.** ~~Agree what `insert()` and `search()` return for a string still in the memtable.~~ Decided: `SortedStore` returns no offsets (`put`, `delete -> bool`, `contains -> bool`), so the question does not arise.
- **O6.** `test_sorted_segments.py`: flush when the table is full, sorted order inside a segment, lookups through the sparse index, a deleted string, recovery of the memtable from the log after a restart, and both Unicode spellings of one word.

**Done when:** the tests in `test_sorted_segments.py` pass, and every other test still passes.

### Everyone

- Each task is an issue with one person assigned, and each defect found is an issue labelled `defect` and `phase-2`.
- Every pull request is approved on GitHub by another team member before it is merged (`CONTRIBUTING.md`).
- Keep the delivery data in `README.md`, sections 6 and 7, up to date: points, velocity and roles.

## 3. Order and dependencies

```text
S1–S5 (Miguel) ──┬──> H2 (Hugo, merge() in segments.py) ──┬──> T1 (Miguelchi)
                 │                                         └──> L1 merge step (Lucía)
H1, H3 (Hugo) ───┘
S1–S5 (Miguel) ──┬──> L1 without merging, L2 (Lucía)
                 └──> O2–O6 (Miguel, optional)

O1–O6 (Miguel) do not block anyone: the module is standalone.
H1, H3 (Hugo) and T2–T3 (Miguelchi) can start now.  L3 (Lucía) goes last.
```

| Date (proposal) | Milestone |
|---|---|
| Sat, Dec 5 | S1–S5 merged. H1 and H3 ready in their branch. |
| Tue, Dec 8 | H2 merged. L1 and L2 merged. T3 merged. |
| Thu, Dec 10 | T1 and T2 merged. O2–O6 merged, or left out of E2 if not ready. |
| Fri, Dec 11 – Mon, Dec 14 | L3: release-please opens the release pull request; the team reviews it and merges it. |
| Tue, Dec 15 | `v2.0.0` is on GitHub. |

Miguel owns `segments.py` and `sorted_segments.py`; Hugo owns `merge.py`; Lucía owns `bbdd.py`. `segments.py` is shared with Hugo for H2: he writes `merge.py` first and only touches `segments.py` after Miguel's pull request is merged, so their changes do not conflict. Nobody edits a file owned by someone else without saying so in the daily Scrum.

## 4. Interfaces

```python
# segments.py (Miguel; merge() by Hugo)
class SegmentedStorage:
    def __init__(self, folder: str = "data.log", max_segment_bytes: int = 1024 * 1024): ...
    def append(self, word: str, deleted: bool = False) -> int: ...   # packed offset
    def read(self, offset: int) -> str: ...
    def records(self): ...    # yields (packed offset, word, deleted), oldest segment first
    def merge(self) -> bool: ...   # True if any segments were merged
    records_read: int

# merge.py (Hugo)
def generation(first: int, last: int) -> int: ...
def merge_files(folder: str, older: str, newer: str, keep_tombstones: bool) -> str: ...  # new name
def cleanup(folder: str) -> None: ...

# sorted_segments.py (Miguel, optional, standalone)
class SortedStore:
    def __init__(self, folder: str = "sorted.log", max_entries: int = 1000, sparse_every: int = 16): ...
    def put(self, word: str) -> None: ...
    def delete(self, word: str) -> bool: ...
    def contains(self, word: str) -> bool: ...   # exact search
    def flush(self) -> None: ...
    records_read: int

# storage.py (Miguel): records() now takes an optional start offset
def records(self, start: int = 0): ...
```

`storage.py` (one segment) and `hash_index.py` keep their E1 interfaces.

## 5. Team decisions still in force from E1

- The database is built from scratch: only Python's standard library in the database code, and `pytest` for the tests.
- Inserts are case-sensitive and accept any UTF-8 text, stored in NFC form. Empty strings raise `ValueError` and non-strings `TypeError`, and nothing is written.
- No duplicates: inserting a stored string writes nothing and returns its existing offset.
- Search ignores case and accents but not `ñ`, unless `case_sensitive=True` (`-c`). `delete()` uses the exact string.
- `use_index=False` (`--no-cache`) scans the log instead of using the index, to compare O(n) with O(1).
- Open: key-value pairs (#14) and keeping the case- and accent-insensitive search (#20).
