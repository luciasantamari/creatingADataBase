# Product Backlog — Lightweight String Database

## 1. Project Overview

The goal of this project is to develop a lightweight, persistent database for **text strings** using Python.

The database should be simple to use, efficient for basic operations, and eventually capable of accessing stored data without loading every record into memory.

The **first iteration** was an alphabetical directory with 26 in-memory buckets and a JSON file. The **E1 delivery** (tag `v1.0`) replaces it with an append-only log (`storage.py`) and an in-memory hash index (`hash_index.py`), both used by `bbdd.py`. **Phase 2** (E2, tag `v2.0.0`) splits the log into segments and merges them.

### Main Objectives

- Provide fast string insertion, searching, and deletion.
- Preserve data between application restarts.
- Reduce unnecessary disk writes and memory usage.
- Keep the architecture simple and modular.
- Ensure reliability through automated testing.

## 2. Usage

The database is a Python class, with a small command-line interface on top.

```python
from bbdd import AlphabeticalDirectory

db = AlphabeticalDirectory("data.log")   # data.log is a folder of segment files

offset = db.insert("canción")            # packed offset of the record (section 7)
db.insert("Boat")
db.insert("boat")

db.search("CANCION")                     # [offset]: ignores case and accents
db.search("BOAT")                        # two offsets, lowest first
db.search("Boat", case_sensitive=True)   # exact match only: one offset
db.search("missing")                     # []

db.delete("boat")                        # True: exact string only, "Boat" stays
db.delete("boat")                        # False: no longer stored
db.close()
```

| Method | Returns | Notes |
|---|---|---|
| `AlphabeticalDirectory(filename="data.log", use_index=True, max_segment_bytes=1048576)` | — | `filename` is the folder that holds the segments. Rebuilds the index by reading every segment. With `use_index=False` there is no index and every operation scans the log (O(n)), to compare with the indexed mode (O(1)). |
| `insert(word)` | `int` | Offset of the record, which packs the segment number and the byte offset inside it. A merge can change it later; `search()` returns the current one. Inserting a string that is already stored writes nothing and returns its existing offset. |
| `search(word, case_sensitive=False)` | `list[int]` | Offsets of every matching string, lowest first, or `[]`. By default case and accents are ignored, but `ñ` is not: `search("ano")` does not find `"año"`. |
| `delete(word)` | `bool` | `True` if the exact string was stored and a deletion marker was appended. `False` otherwise, and nothing is written. |
| `close()` | `None` | Currently does nothing: every write opens and closes the file. |

**Rules for the stored strings (system requirements):**

- Any UTF-8 text is accepted. Strings are stored in Unicode NFC form, so the two ways of writing `"canción"` are the same string.
- Strings are case-sensitive: `"Boat"` and `"boat"` are two different strings.
- A non-string raises `TypeError`. An empty string raises `ValueError`. Neither writes anything.
- A malformed record in the log, such as a final line cut by a power failure, raises `ValueError` with its byte offset when the database opens (with `use_index=False`, at the first operation that reads it). The database does not repair it (see US-09 and `TECH_DEBT.md`).

**Command line:**

```bash
python bbdd.py insert "Boat"
python bbdd.py search boat              # ignores case and accents
python bbdd.py search Boat -c           # exact match
python bbdd.py delete Boat
python bbdd.py search boat --no-cache   # without the index
```

`--db` chooses the folder and `--max-segment-bytes` the segment size. Errors are printed and the exit code is not 0.

**File format:** a folder of segment files (section 7), each with one JSON object per line, in UTF-8: `{"word": "boat", "deleted": false}`. A deletion appends `{"word": "boat", "deleted": true}`; closed segments are never edited, only replaced by a merged one. A v1 `data.log` file cannot be opened by v2: the path must be a folder.

## 3. Product Backlog

User stories are written with the INVEST principles in mind and prioritized using the MoSCoW method.

Story points are preliminary estimates and should be validated by the development team.

### Development Status Definitions

| Status | Meaning |
|---|---|
| **DONE** | Implemented, verified against all acceptance criteria, reviewed, and merged. |
| **CRITERIA MET** | Every acceptance criterion passes on `main`, but the change has no recorded review, so it is not DONE. |
| **PARTIAL** | Basic functionality exists, but at least one acceptance criterion is not yet met. |
| **IN PROGRESS** | Work has begun, but the feature is not ready for acceptance. |
| **PLANNED** | Agreed upon but not started. |
| **BLOCKED** | Cannot proceed until another task or decision is completed. |
| **OUT OF SCOPE (E1)** | Intentionally excluded from the initial delivery; not necessarily excluded from the project. |

> **Important:** Status is based on the complete acceptance criteria, checked against the E2 code: 121 tests in six test files, all run by CI together with `ruff` and coverage. No pull request merged so far has a review recorded on GitHub, so under our Definition of Done no story is DONE yet.

| ID | User Story | Priority | Story Points | Development Status | Current State |
|---|---|---|---:|---|---|
| US-01 | As a user, I want to store a string so that I can access it later. | Must | 3 | **CRITERIA MET** | `insert()` appends a record with `Storage.append()`, adds its offset to the index and returns it. |
| US-02 | As a user, I want to find a stored string so that I can check whether it exists. | Must | 3 | **CRITERIA MET** | `search()` uses the hash index. `test_index_reads_zero_records_vs_scan_reads_n` shows 0 records read with the index and N without it. `-c` on the command line does the same as `case_sensitive=True`. |
| US-03 | As a user, I want to delete a stored string so that it is no longer available. | Must | 3 | **CRITERIA MET** | `delete()` appends a deletion marker and removes the string from the index; `test_deletion_persists_after_restart` covers the restart. |
| US-04 | As a user, I want my strings to remain available after restarting the application so that they are not lost. | Must | 5 | **CRITERIA MET** | Opening the database replays the log with `HashIndex.rebuild(storage.records())`. |
| US-05 | As a developer, I want automated unit tests so that I can verify database operations. | Must | 3 | **CRITERIA MET** | 121 pytest tests. The database tests in `tests.py` run in both the indexed and the sequential mode. |
| US-06 | As a developer, I want tests to run automatically on GitHub so that errors are detected before changes are merged. | Must | 2 | **CRITERIA MET** | `.github/workflows/tests.yml` runs every test file, `ruff` and the coverage report on every push and pull request. |
| US-07 | As a user, I want duplicate insertions to have a predictable result so that no duplicate active strings are created. | Should | 2 | **CRITERIA MET** | A duplicate insert returns the existing offset and writes nothing (`test_duplicate_does_not_append`). The same holds after a restart (`test_duplicate_after_restart_does_not_append`). |
| US-08 | As a user, I want invalid inputs to be handled predictably so that incorrect operations do not corrupt the database. | Should | 3 | **CRITERIA MET** | `insert`, `search` and `delete` reject non-strings (`TypeError`) and empty strings (`ValueError`) without writing; Unicode is stored in NFC. |
| US-09 | As a user, I want the database to recover from an incomplete final record so that an interrupted write does not prevent startup. | Should | 5 | **PLANNED** | An incomplete final record is detected (`ValueError` with its offset), but not repaired: the database does not open until the line is removed by hand. |
| US-10 | As a user, I want obsolete records to be compacted so that disk space is not unnecessarily wasted. | Could | 8 | **CRITERIA MET** | Closed segments are merged with the generation rule, which removes obsolete records; deletion markers go when the oldest segment is included (`test_merge.py`, `tests.py`). |
| US-11 | As a user, I want an ordered index using a B+ tree so that I can efficiently search strings within a range. | Won't (E1) | 13 | **OUT OF SCOPE (E1)** | An in-memory hash index is planned first. |
| US-12 | As a user, I want to execute SQL-like queries so that I can interact with the database using a query language. | Won't (E1) | 13 | **OUT OF SCOPE (E1)** | Not included in the initial delivery. |

## 4. Acceptance Criteria

### US-01 — Store Strings
- The database accepts a valid text string.
- A new insertion is appended to the storage file without rewriting earlier records.
- The index stores the inserted string's file offset.
- The string can be found immediately after insertion.

### US-02 — Find Strings
- Existing strings can be found using the index.
- Search returns a list of byte offsets; missing strings produce an empty list.
- Searching does not require scanning all stored records (O(1) with the index enabled, verified with the storage's own `records_read` counter with the index on and off).
- By default, search ignores case and accents (but not `ñ`) and can return several matches, such as `"boat"` and `"Boat"`; with `-c` (`case_sensitive=True`) it requires an exact match.

### US-03 — Delete Strings
- Existing strings can be deleted.
- A deletion marker is appended to the storage file.
- Deleted strings are removed from the active index.
- A deleted string is no longer found, including after restart.

### US-04 — Data Persistence
- Strings remain available after restarting the application.
- The in-memory hash index is reconstructed from the storage file at startup.
- Deleted strings remain logically deleted after restart.
- Duplicate insertions do not create multiple active entries.

### US-05 — Unit Testing
- Tests cover insertion, searching, deletion, and persistence.
- Tests cover missing strings and repeated operations.
- Tests run successfully using `pytest`.

### US-06 — Continuous Integration
- GitHub Actions runs the test suite automatically.
- Tests run on pull requests targeting `main`.
- Failed tests are reported by the workflow.
- The workflow succeeds when all tests pass.

### US-07 — Duplicate Handling
- Inserting an existing string does not create another active entry.
- Searching still returns the existing string's recorded location or agreed result.
- Behavior is consistent after restarting.

### US-08 — Input Validation
- Non-string inputs are rejected with clear errors.
- Empty strings are handled according to a documented policy.
- Invalid operations do not modify stored data.
- Unicode (UTF-8) characters are handled consistently.

### US-09 — Incomplete Write Recovery
- Startup detects an incomplete final record.
- Previously completed records remain accessible.
- Recovery does not silently ignore corruption in earlier records.

### US-10 — Storage Compaction
- Compaction removes obsolete or deleted records.
- All active strings remain available.
- The index is correctly rebuilt or updated after compaction.
- The compacted file is not larger than the original file.

### US-11 — B+ Tree Index
- Strings are maintained in sorted key order.
- Searching for existing strings returns the correct results.
- Range queries return matching strings in order.
- Node splitting preserves the tree's structural invariants.

### US-12 — SQL-like Query Interface
- The database accepts a documented subset of SQL-like commands.
- Supported commands produce the same results as the underlying database operations.
- Invalid commands produce understandable errors.

## 5. Priority Summary

| Priority | Stories | Story Points |
|---|---|---:|
| Must Have | US-01 to US-06 | 19 |
| Should Have | US-07 to US-09 | 10 |
| Could Have | US-10 | 8 |
| Won't Have (E1) | US-11 to US-12 | 26 |
| **Total** | **12 stories** | **63** |

The Won't Have category refers to the first delivery, not necessarily the entire project.

## 6. E1 Delivery — `v1.0`

**Deadline:** November 3, 2026. **Delivered:** tag `v1.0` on commit `ffdb205`, created on December 2, 2026, with CI passing.

### Points and velocity

| | Story points |
|---|---:|
| Planned for E1 (Must and Should, US-01 to US-09) | 29 |
| Acceptance criteria met at `v1.0` (US-01 to US-06 and US-08) | 22 |
| DONE under our Definition of Done (requires a recorded review) | 0 |

**Velocity: 22 points.** E1 was one iteration, and we count the stories whose acceptance criteria passed at `v1.0`. With the 15 points of phase 2 (section 7), that gives 15 ÷ 22 = 0.7, so one iteration.

### Roles

We did not write the roles down during E1. These are taken from what each person did in the commits and pull requests:

| Person | Role in E1 | What the history shows |
|---|---|---|
| Miguel | Product owner and developer | Backlog, user stories and requirements in `README.md` and `TASKS.md`; `storage.py` |
| Hugo | Scrum Master and developer | First prototype, CI workflow and benchmark; integration in `bbdd.py`; merged work from others |
| Lucía | Developer | `hash_index.py` and its tests |
| Miguelchi | Developer | Tests of the database and of the storage |

### Experiment: log size and index rebuild time

A string database has no update operation, so the closest equivalent of "one key written a million times" is inserting and deleting the same word: each pair appends two records.

| Writes | Records in the log | Log size | Write time | Index rebuild time |
|---:|---:|---:|---:|---:|
| 1,000,001 | 1,000,001 | 38,500,039 bytes (38.5 MB) | 90.1 s | 2.58 s |

Measured once on tag `v1.0`, Python 3.13.2 on Windows, with the index enabled. The script inserts and deletes `"language"` 500,000 times, inserts it once more, and then opens the database again; the rebuild time is that opening. Only the last record, 39 bytes, is live: the other 38.5 MB are obsolete, which is what segments and merging (phase 2) remove.

## 7. Phase 2 — E2 (`v2.0.0`, due December 15, 2026)

### System requirements

Agreed by the team on December 2, 2026. The work is split by person in `TASKS.md`.

- **Segments.** The `filename` given to the database (`data.log` by default) becomes a folder. The log is split into files inside it named `segment-000001.log`, `segment-000002.log`, … numbered upwards and never renamed. Only the newest segment, the active one, receives writes.
- **Maximum segment size: 1 MiB** (1,048,576 bytes), configurable as `max_segment_bytes`. A segment is closed after the write that makes it reach or exceed that size, and is never modified again. The next write starts the next number.
- **Offsets.** `insert()` and `search()` still return one integer per record, which packs the segment number and the byte offset inside the segment: `(segment_number - 1) << 32 | offset_in_segment`. The first record is still offset `0`, and offsets still grow in write order. A merge moves records, so an offset returned before a merge can change after it; `search()` always returns the current ones.
- **Index.** `HashIndex` keeps storing those integers, so its interface does not change. After a merge, the index is rebuilt from the segments.
- **Reading.** `get`/`search` find the segment from the high bits of the offset, including closed and merged segments. Rebuilding the index reads the segments from oldest to newest, so later records win.
- **Merge rule (generations).** A newly closed segment has generation 0; a merged segment that covers 2ᵍ original segments has generation g. Whenever the two newest closed segments have the same generation, they are merged into one segment of the next generation, and the check repeats. The result keeps the last record of each string, in write order.
- **Merged file names.** A merged segment is named after the range it replaces, for example `segment-000003-000004.log`.
- **Safe merge.** Write the result to a temporary file and `fsync` it; rename it with `os.replace` to its range name; delete the merged segments. At startup, delete temporary files and any segment covered by a range.
- **Deletion markers.** A merge removes a deletion marker only if it includes the oldest segment; otherwise the marker is copied, so the deleted string cannot come back after a restart.
- **Optional: sorted segments** (S10). `SortedStore` in `sorted_segments.py` is a standalone module, **not connected to `bbdd.py`**, so the mandatory path does not depend on it. It offers `put(word)`, `delete(word) -> bool` and `contains(word) -> bool`, with exact search only (case and accents count) and no offsets:
  - Every write goes first to `wal.log` and then to an in-memory table. On startup, `wal.log` is replayed into the table.
  - When the table holds `max_entries` words (default 1,000), it is written as `sorted-000001.log`, `sorted-000002.log`, … sorted by word, and then `wal.log` is removed.
  - Each segment keeps a sparse index in memory: one word out of every `sparse_every` (default 16), with its offset. A lookup jumps to the closest earlier word and reads forward until it finds the word or passes it.
  - Reads check the table first, then the segments from newest to oldest. A deletion marker hides the word in every older segment.
  - Sorted segments are not merged (`TECH_DEBT.md`, TD-11).
- **Open decision:** whether to move to key-value pairs, as the client asks in issue #14. Segments do not depend on it: each segment is a `Storage` file, so key-value pairs would only change the record format inside `storage.py`.

### Methodology

We use **Scrum**: one product backlog ordered with MoSCoW, sprints of fixed length, and the product owner, Scrum Master and developer responsibilities, which should rotate at each delivery. Branches follow GitHub Flow (see `CONTRIBUTING.md`).

Phase 2 was one iteration, from December 2 (work split in `TASKS.md`) to December 15 (delivery).

| Question | Our answer |
|---|---|
| Do the requirements change? | Yes. Each session adds parts to the database, and our client team asks for changes such as key-value pairs (#14). Short sprints let us adjust every week. |
| How much does a failure cost? | Little: losing data costs us time and marks, not money or lives. We do not need a planned V-model or formal methods. |
| How many teams are there? | One team of four people, so plain Scrum is enough; there is nothing to coordinate across teams. |
| Is there an external supervisor? | The professor reviews each delivery through its tag, issues and pull requests. We keep every change traceable: one issue per story, one pull request per change, and a changelog generated by release-please. |

### Delivery data

**Points.** Phase 2 uses the estimates of the original backlog; it had no separate planning poker.

| Story | Estimated | Acceptance criteria met |
|---|---:|---:|
| US-10: compaction, with segments and merging | 8 | 8 |
| US-07: duplicate handling, carried over from E1 | 2 | 2 |
| US-09: recovery from an incomplete write, carried over from E1 | 5 | 0 |
| **Total** | **15** | **10** |

US-09 stays open as technical debt (TD-02).

**Roles.** Also taken from the commits and pull requests:

| Person | Role in E2 | What the history shows |
|---|---|---|
| Miguel | Product owner and developer | Phase 2 requirements and work split; segments, sorted segments and final integration |
| Hugo | Scrum Master and developer | Segment merging and startup cleanup, command line; merged most of the pull requests |
| Lucía | Developer | Segments in `bbdd.py` and the release-please workflow |
| Miguelchi | Developer | Merge tests, `ruff` and coverage in CI |

The product owner and the Scrum Master did not change between E1 and E2. They must rotate in E3.

**Defects.** #15 (words that do not start with a letter) and #30 (the command line hid validation errors) are fixed. A defect found while integrating, where `delete` without the index skipped the merge rule, was fixed in #32 with a regression test.

From E2 on, every delivery records its estimated and completed points and its roles in this README, reports each defect as an issue labelled `defect` and `phase-2`, each requirement change as an issue labelled `requirement-change`, and keeps `TECH_DEBT.md` up to date.

## 8. Definition of Done

A user story is complete when:

1. Its acceptance criteria have been satisfied.
2. Appropriate automated tests exist.
3. All relevant tests pass locally and in GitHub Actions.
4. Code has been reviewed and approved by another team member.
5. Changes have been merged into `main` through a pull request.
6. Documentation has been updated where necessary.

## 9. Technical Constraints

- **Programming language:** Python 3.
- **Stored data:** Text strings only in the current scope.
- **Storage:** Local folder of append-only segments of 1 MiB (JSON Lines, opened in binary mode so offsets are byte positions).
- **Indexing:** In-memory dictionary keyed by the normalized string (lowercase, accents removed, `ñ` kept), mapping each exact string to its packed offset.
- **Testing:** pytest.
- **Version control:** Git and GitHub.
- **Continuous integration:** GitHub Actions (Python 3.12, runs `ruff`, every test file and the coverage report on every push and pull request); release-please publishes the versions.
- **External dependencies:** Only Python's standard library in the database code; pytest, pytest-cov and ruff for the checks.

This is an educational project. Simplicity, correctness, maintainability, and measured performance take priority over unnecessary features.
