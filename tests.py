
import pytest

from bbdd import AlphabeticalDirectory


def _total_size(folder):
    """Total bytes of all log segments in the database folder."""
    if not folder.exists() or not folder.is_dir():
        return 0

    return sum(
        p.stat().st_size
        for p in folder.rglob("*.log")
        if p.is_file()
    )


@pytest.fixture(params=[True, False], ids=["indexed", "sequential"])
def directory(tmp_path, request):
    path = str(tmp_path / "data.log")
    db = AlphabeticalDirectory(path, use_index=request.param)

    yield db

    db.close()


def test_duplicate_does_not_append(directory, tmp_path):
    first = directory.insert("boat")

    folder = tmp_path / "data.log"
    size_before = _total_size(folder)

    assert directory.insert("boat") == first
    assert _total_size(folder) == size_before
    assert directory.search("boat", case_sensitive=True) == [first]


def test_case_insensitive_and_exact_search(directory):
    first = directory.insert("Boat")

    assert directory.search("boat") == [first]
    assert directory.search("BOAT") == [first]
    assert directory.search("boat", case_sensitive=True) == []
    assert directory.search("Boat", case_sensitive=True) == [first]


def test_unicode_nfc_equivalence(directory, tmp_path):
    composed = directory.insert("canción")

    folder = tmp_path / "data.log"
    size_before = _total_size(folder)

    decomposed = directory.insert("cancio\u0301n")

    assert decomposed == composed
    assert _total_size(folder) == size_before
    assert directory.search("cancio\u0301n", case_sensitive=True) == [composed]


@pytest.mark.parametrize("word", ["", None, 42, ["boat"]])
def test_invalid_insert_does_not_write(directory, tmp_path, word):
    folder = tmp_path / "data.log"
    before = _total_size(folder)

    expected = ValueError if word == "" else TypeError

    with pytest.raises(expected):
        directory.insert(word)

    after = _total_size(folder)

    assert after == before


@pytest.mark.parametrize("word", ["", None, 42])
def test_invalid_search_and_delete(directory, word):
    expected = ValueError if word == "" else TypeError

    with pytest.raises(expected):
        directory.search(word)

    with pytest.raises(expected):
        directory.delete(word)


@pytest.mark.parametrize(
    "word",
    ["Ñandú", "你好 🌍", "a/b:c?", "hello world", "😀"]
)
def test_utf8_and_special_characters(directory, word):
    offset = directory.insert(word)

    assert directory.search(word, case_sensitive=True) == [offset]


@pytest.mark.parametrize("use_index", [True, False], ids=["indexed", "sequential"])
def test_restart_persistence(tmp_path, use_index):
    path = str(tmp_path / "data.log")

    first_db = AlphabeticalDirectory(path, use_index=use_index)
    offset = first_db.insert("canción")
    first_db.insert("boat")
    first_db.close()

    second_db = AlphabeticalDirectory(path, use_index=use_index)

    try:
        assert second_db.search("CANCION") == [offset]
    finally:
        second_db.close()


@pytest.mark.parametrize("use_index", [True, False], ids=["indexed", "sequential"])
def test_deletion_persists_after_restart(tmp_path, use_index):
    path = str(tmp_path / "data.log")

    first_db = AlphabeticalDirectory(path, use_index=use_index)
    first_db.insert("boat")
    surviving = first_db.insert("sail")

    assert first_db.delete("boat") is True
    first_db.close()

    second_db = AlphabeticalDirectory(path, use_index=use_index)

    try:
        assert second_db.search("boat") == []
        assert second_db.search("sail") == [surviving]
    finally:
        second_db.close()


@pytest.mark.parametrize("use_index", [True, False], ids=["indexed", "sequential"])
def test_appended_records_and_reinsertion(tmp_path, use_index):
    path = str(tmp_path / "data.log")

    db = AlphabeticalDirectory(path, use_index=use_index)

    old = db.insert("old")
    removed = db.insert("remove")

    for i in range(10):
        db.insert(f"item{i}")

    assert db.delete("remove") is True

    new = db.insert("remove")

    assert new > removed
    assert db.search("old", case_sensitive=True) == [old]
    assert db.search("remove", case_sensitive=True) == [new]

    db.close()

    reopened = AlphabeticalDirectory(path, use_index=use_index)

    try:
        assert reopened.search("old", case_sensitive=True) == [old]
        assert reopened.search("remove", case_sensitive=True) == [new]
        assert reopened.search("item9", case_sensitive=True)
    finally:
        reopened.close()


@pytest.mark.parametrize("size", [100, 1000])
def test_index_reads_zero_records_vs_scan_reads_n(tmp_path, size):
    """Measure record decoding, not elapsed time."""
    path = str(tmp_path / "data.log")

    writer = AlphabeticalDirectory(path, use_index=True)
    offsets = [writer.insert(f"word{i}") for i in range(size)]
    writer.close()

    indexed = AlphabeticalDirectory(path, use_index=True)
    sequential = AlphabeticalDirectory(path, use_index=False)

    try:
        indexed_before = indexed.storage.records_read
        indexed_result = indexed.search(f"word{size - 1}")
        indexed_delta = indexed.storage.records_read - indexed_before

        sequential_before = sequential.storage.records_read
        sequential_result = sequential.search(f"word{size - 1}")
        sequential_delta = sequential.storage.records_read - sequential_before

        assert indexed_result == sequential_result == [offsets[-1]]
        assert indexed_delta == 0
        assert sequential_delta == size

    finally:
        indexed.close()
        sequential.close()
