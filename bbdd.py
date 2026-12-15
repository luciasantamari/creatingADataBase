import argparse
from html import parser
import unicodedata

from hash_index import HashIndex
from storage import Storage

DEFAULT_MAX_SEGMENT_BYTES = 1024 * 1024 

def _prepare(word):
    if not isinstance(word, str):
        raise TypeError("word must be a str")
    if word == "":
        raise ValueError("word cannot be empty")
    return unicodedata.normalize("NFC", word)


class AlphabeticalDirectory:
    def __init__(self, filename="data.log", use_index=True, max_segment_bytes=DEFAULT_MAX_SEGMENT_BYTES):
        self.storage = SegmentedStorage(filename, max_segment_bytes=max_segment_bytes)
        self.index = HashIndex() if use_index else None
        if self.index is not None:
            self.index.rebuild(self.storage.records())

    def _get_index(self):
        if self.index is not None:
            return self.index
        idx = HashIndex()
        idx.rebuild(self.storage.records())
        return idx

    def _merge_after_write(self):
        if not self.storage.merge():
            return False
        if self.index is not None:
            self.index.rebuild(self.storage.records())
        return True

    def insert(self, word):
        word = _prepare(word)
        existing = self._get_index().find(word, case_sensitive=True)
        if existing:
            return existing[0]

        offset = self.storage.append(word)
        if self.index is not None:
            self.index.add(word, offset)
        if self._merge_after_write():
            offset = self._get_index().find(word, case_sensitive=True)[0]
        return offset
        

    def search(self, word, case_sensitive=False):
        word = _prepare(word)
        return self._get_index().find(word, case_sensitive=case_sensitive)

    def delete(self, word):
        word = _prepare(word)
        if not self._get_index().find(word, case_sensitive=True):
            return False

        self.storage.append(word, deleted=True)
        if self.index is not None:
            self.index.remove(word)
            self._merge_after_write()
        return True

    def close(self):
        pass


def main():
    parser = argparse.ArgumentParser(description="Lightweight persistent string database.")
    parser.add_argument("action", choices=["insert", "search", "delete"], help="Operation to perform")
    parser.add_argument("word", help="Target string")
    parser.add_argument("--db", default="data.log", help="Segments folder (default: data.log)")    
    parser.add_argument("-c", "--case-sensitive", action="store_true", help="Exact match search")
    parser.add_argument("--no-cache", action="store_true", help="Disable the in-memory hash index")
    parser.add_argument("--max-segment-bytes", type=int, default=DEFAULT_MAX_SEGMENT_BYTES,
                        help="Maximum size of a segment in bytes (default: 1 MiB)")
    args = parser.parse_args()

    db = AlphabeticalDirectory(args.db, use_index=not args.no_cache,
                               max_segment_bytes=args.max_segment_bytes)
    try:
        if args.action == "insert":
            print(db.insert(args.word))
        elif args.action == "search":
            offsets = db.search(args.word, case_sensitive=args.case_sensitive)
            if not offsets:
                print("Not found.")
            for offset in offsets:
                print(f"{offset}: {db.storage.read(offset)}")
        elif args.action == "delete":
            print("Deleted." if db.delete(args.word) else "Not found.")
    finally:
        db.close()

            
if __name__ == "__main__":
    main()

