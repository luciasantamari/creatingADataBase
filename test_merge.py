from pathlib import Path

import pytest

import merge
from merge import generation, merge_files
from segments import SegmentedStorage
from storage import Storage


@pytest.mark.parametrize(
    ("first", "last", "expected"),
    [(1, 1, 0), (7, 7, 0), (5, 6, 1), (1, 4, 2), (9, 16, 3)],
)
def test_generation_uses_inclusive_range_size(first, last, expected):
    assert generation(first, last) == expected


def test_closed_segments_merge_in_equal_generation_pairs(tmp_path):
    storage = SegmentedStorage(str(tmp_path), max_segment_bytes=1)
    expected_names = {
        1: ["segment-000001.log"],
        2: ["segment-000001-000002.log"],
        3: ["segment-000001-000002.log", "segment-000003.log"],
        4: ["segment-000001-000004.log"],
        6: ["segment-000001-000004.log", "segment-000005-000006.log"],
        10: ["segment-000001-000008.log", "segment-000009-000010.log"],
    }
    words = []
    for number in range(1, 11):
        words.append(f"word-{number}")
        storage.append(words[-1])
        assert storage.merge() is (number % 2 == 0)
        if number in expected_names:
            assert sorted(path.name for path in tmp_path.iterdir()) == expected_names[number]

    reopened = SegmentedStorage(str(tmp_path), max_segment_bytes=1)
    records = list(reopened.records())
    assert [(word, deleted) for _, word, deleted in records] == [
        (word, False) for word in words
    ]
    assert [reopened.read(offset) for offset, _, _ in records] == words


@pytest.mark.parametrize("keep_tombstones", [True, False], ids=["keep", "drop"])
def test_merge_keeps_last_records_in_write_order(tmp_path, keep_tombstones):
    older = "segment-000003.log"
    newer = "segment-000004.log"
    first = Storage(tmp_path / older)
    first.append("repeat")
    first.append("removed")
    first.append("zebra")
    second = Storage(tmp_path / newer)
    second.append("removed", deleted=True)
    second.append("repeat", deleted=True)
    second.append("apple")
    second.append("repeat")

    name = merge_files(str(tmp_path), older, newer, keep_tombstones)

    assert name == "segment-000003-000004.log"
    assert {path.name for path in tmp_path.iterdir()} == {name}
    expected = [("zebra", False), ("apple", False), ("repeat", False)]
    if keep_tombstones:
        expected.insert(1, ("removed", True))
    records = Storage(tmp_path / name).records()
    assert [(word, deleted) for _, word, deleted in records] == expected


def test_tombstone_is_discarded_when_a_cascade_reaches_the_oldest_segment(tmp_path):
    storage = SegmentedStorage(str(tmp_path), max_segment_bytes=1)
    storage.append("removed")
    for number in range(2, 5):
        storage.append(f"live-{number}")
        storage.merge()
    storage.append("removed", deleted=True)
    storage.append("live-6")
    assert storage.merge() is True
    removed_records = [
        deleted for _, word, deleted in storage.records() if word == "removed"
    ]
    assert removed_records == [False, True]

    storage.append("live-7")
    storage.append("live-8")
    assert storage.merge() is True
    assert sorted(path.name for path in tmp_path.iterdir()) == ["segment-000001-000008.log"]
    assert [(word, deleted) for _, word, deleted in storage.records()] == [
        (f"live-{number}", False) for number in (2, 3, 4, 6, 7, 8)
    ]


@pytest.mark.parametrize("after_replace", [False, True], ids=["before-rename", "after-rename"])
def test_restart_recovers_an_interrupted_merge(tmp_path, monkeypatch, after_replace):
    storage = SegmentedStorage(str(tmp_path), max_segment_bytes=1)
    storage.append("first")
    storage.append("second")
    originals = {"segment-000001.log", "segment-000002.log"}
    merged = "segment-000001-000002.log"
    events = []
    real_fsync = merge.os.fsync
    real_replace = merge.os.replace

    def sync_output(fd):
        real_fsync(fd)
        events.append("fsync")

    def replace_output(source, target):
        events.append("replace")
        if not after_replace:
            raise OSError("merge interrupted")
        real_replace(source, target)

    def remove_source(path):
        assert Path(path).name in originals
        raise OSError("merge interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(merge.os, "fsync", sync_output)
        patch.setattr(merge.os, "replace", replace_output)
        if after_replace:
            patch.setattr(merge.os, "remove", remove_source)
        with pytest.raises(OSError, match="merge interrupted"):
            storage.merge()

    assert events == ["fsync", "replace"]
    extra_file = merged if after_replace else f"{merged}.tmp"
    assert {path.name for path in tmp_path.iterdir()} == originals | {extra_file}
    reopened = SegmentedStorage(str(tmp_path), max_segment_bytes=1)
    assert {path.name for path in tmp_path.iterdir()} == ({merged} if after_replace else originals)
    records = list(reopened.records())
    assert [(word, deleted) for _, word, deleted in records] == [
        ("first", False),
        ("second", False),
    ]
    assert [reopened.read(offset) for offset, _, _ in records] == ["first", "second"]
