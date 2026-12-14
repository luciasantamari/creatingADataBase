import os

from sorted_segments import SortedStore
from storage import Storage


def files(folder):
    return sorted(os.listdir(folder))


def words_in(path):
    return [word for _, word, _ in Storage(str(path)).records()]


def test_records_can_start_at_an_offset(tmp_path):
    storage = Storage(str(tmp_path / "data.log"))
    storage.append("boat")
    second = storage.append("sail")
    storage.append("canoe")
    assert [word for _, word, _ in storage.records(second)] == ["sail", "canoe"]


def test_put_then_contains_before_any_flush(tmp_path):
    store = SortedStore(str(tmp_path / "sorted.log"), max_entries=10)
    store.put("boat")
    assert store.contains("boat")
    assert not store.contains("sail")
    assert files(tmp_path / "sorted.log") == ["wal.log"]


def test_full_table_is_flushed_as_a_sorted_segment(tmp_path):
    folder = tmp_path / "sorted.log"
    store = SortedStore(str(folder), max_entries=3)
    for word in ("sail", "boat", "canoe"):
        store.put(word)
    assert files(folder) == ["sorted-000001.log"]          # the log was emptied
    assert words_in(folder / "sorted-000001.log") == ["boat", "canoe", "sail"]
    assert store.memtable == {}


def test_lookup_uses_the_sparse_index(tmp_path):
    store = SortedStore(str(tmp_path / "sorted.log"), max_entries=12, sparse_every=4)
    words = [f"word{i:02d}" for i in range(12)]
    for word in words:
        store.put(word)
    for word in words:
        before = store.records_read
        assert store.contains(word)
        assert store.records_read - before <= 4                 # never more than one stretch
    assert not store.contains("aaa")                            # before the first word
    assert not store.contains("word05x")                        # between two words
    assert not store.contains("zzz")                            # after the last word


def test_delete_hides_a_word_from_an_older_segment(tmp_path):
    folder = tmp_path / "sorted.log"
    store = SortedStore(str(folder), max_entries=2)
    store.put("boat")
    store.put("sail")                                           # segment 1: boat, sail
    assert store.delete("boat") is True                         # deletion marker in memory
    assert not store.contains("boat")
    store.put("canoe")                                          # segment 2: boat (deleted), canoe
    assert files(folder) == ["sorted-000001.log", "sorted-000002.log"]
    assert not store.contains("boat")
    assert store.contains("sail")
    assert store.contains("canoe")


def test_delete_of_a_missing_word_writes_nothing(tmp_path):
    folder = tmp_path / "sorted.log"
    store = SortedStore(str(folder), max_entries=10)
    assert store.delete("ghost") is False
    assert not (folder / "wal.log").exists()


def test_memtable_is_recovered_from_the_log_after_a_restart(tmp_path):
    folder = str(tmp_path / "sorted.log")
    store = SortedStore(folder, max_entries=10)
    store.put("boat")
    store.put("sail")
    store.delete("boat")
    reopened = SortedStore(folder, max_entries=10)
    assert not reopened.contains("boat")
    assert reopened.contains("sail")


def test_segments_and_sparse_index_are_rebuilt_after_a_restart(tmp_path):
    folder = str(tmp_path / "sorted.log")
    store = SortedStore(folder, max_entries=4, sparse_every=2)
    for word in ("d", "b", "a", "c", "e"):                      # a-d flushed, e stays in memory
        store.put(word)
    reopened = SortedStore(folder, max_entries=4, sparse_every=2)
    for word in ("a", "b", "c", "d", "e"):
        assert reopened.contains(word)
    assert not reopened.contains("f")
    
def test_both_unicode_spellings_are_the_same_word(tmp_path):
    store = SortedStore(str(tmp_path / "sorted.log"), max_entries=10)
    store.put("cancio\u0301n")              # "o" followed by a combining accent
    assert store.contains("canci\u00f3n")    # "ó" as one character
    assert store.contains("cancio\u0301n")
    assert len(store.memtable) == 1