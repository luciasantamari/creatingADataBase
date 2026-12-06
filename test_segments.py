import os
import pytest

from segments import SegmentedStorage


def segment_files(folder):
    return sorted(name for name in os.listdir(folder) if name.endswith(".log"))


def test_first_record_is_offset_zero(tmp_path):
    storage = SegmentedStorage(str(tmp_path / "data.log"), max_segment_bytes=100)
    assert storage.append("boat") == 0
    assert segment_files(tmp_path / "data.log") == ["segment-000001.log"]


def test_full_segment_is_closed_and_a_new_one_starts(tmp_path):
    folder = tmp_path / "data.log"
    storage = SegmentedStorage(str(folder), max_segment_bytes=60)
    first = storage.append("boat")          # 35 bytes: segment 1 stays open
    second = storage.append("sail")         # 70 bytes: segment 1 is now full
    third = storage.append("canoe")         # goes to segment 2
    assert segment_files(folder) == ["segment-000001.log", "segment-000002.log"]
    assert first < second < third
    assert third >> 32 == 1                 # segment 2 lives in the high bits
    assert third & 0xFFFFFFFF == 0          # first record of segment 2


def test_read_finds_words_in_closed_and_active_segments(tmp_path):
    storage = SegmentedStorage(str(tmp_path / "data.log"), max_segment_bytes=60)
    offsets = {word: storage.append(word) for word in ("boat", "sail", "canoe")}
    for word, offset in offsets.items():
        assert storage.read(offset) == word


def test_records_in_write_order_across_segments(tmp_path):
    storage = SegmentedStorage(str(tmp_path / "data.log"), max_segment_bytes=60)
    offsets = [storage.append(word) for word in ("boat", "sail", "canoe")]
    storage.append("boat", deleted=True)
    assert list(storage.records()) == [
        (offsets[0], "boat", False),
        (offsets[1], "sail", False),
        (offsets[2], "canoe", False),
        (offsets[2] + 36, "boat", True),
    ]


def test_reopen_continues_in_the_open_segment(tmp_path):
    folder = str(tmp_path / "data.log")
    SegmentedStorage(folder, max_segment_bytes=1000).append("boat")
    reopened = SegmentedStorage(folder, max_segment_bytes=1000)
    assert reopened.append("sail") == 35
    assert segment_files(folder) == ["segment-000001.log"]


def test_reopen_after_a_full_segment_starts_the_next(tmp_path):
    folder = str(tmp_path / "data.log")
    SegmentedStorage(folder, max_segment_bytes=30).append("boat")   # 35 bytes: full
    reopened = SegmentedStorage(folder, max_segment_bytes=30)
    assert reopened.append("sail") == 1 << 32
    assert segment_files(folder) == ["segment-000001.log", "segment-000002.log"]
    
def test_read_unknown_segment_raises(tmp_path):
    # crear storage, añadir una palabra
    folder = str(tmp_path / "data.log")
    storage = SegmentedStorage(folder, max_segment_bytes=30)
    storage.append("sail")
    offset = 5 << 32
    with pytest.raises(ValueError):
        storage.read(offset) 
        
def test_failed_append_leaves_no_segment(tmp_path):
    storage = SegmentedStorage(str(tmp_path / "data.log"))
    with pytest.raises(ValueError):
        storage.append("")
    assert storage.segments == []
    assert storage.active is None