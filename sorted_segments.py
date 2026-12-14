import bisect
import os
import re
import unicodedata

from storage import Storage

SEGMENT_NAME = re.compile(r"^sorted-(\d{6})\.log$")


class SortedStore:
    def __init__(self, folder="sorted.log", max_entries=1000, sparse_every=16):
        self.folder = folder
        self.max_entries = max_entries
        self.sparse_every = sparse_every
        self.records_read = 0
        os.makedirs(self.folder, exist_ok=True)
        path = os.path.join(folder, "wal.log")
        self.wal = Storage(path)
        self.segments = []
        self.memtable = {}
        
        for offset, word, deleted in self.wal.records():
            self.memtable[word] = deleted
            
        for name in os.listdir(self.folder):
            path = os.path.join(self.folder, name)
            m = SEGMENT_NAME.match(name)
            if m:
                number = int(m.group(1))
                l = []
                for i, (offset, word, deleted) in enumerate(Storage(path).records()):
                    if i % sparse_every == 0:
                        l.append((word,offset))
                self.segments.append((number, path, l)) 
                  
        self.segments.sort()
            
                    

    def put(self, word):
        word = unicodedata.normalize("NFC",word)
        
        self.wal.append(word)
        self.memtable[word] = False
            
        size = len(self.memtable)      
        if size >= self.max_entries:
            self.flush()

        
    def delete(self, word):
        word = unicodedata.normalize("NFC",word)
        
        
        if self.contains(word):
            self.wal.append(word, deleted=True)
            self.memtable[word] = True
            size = len(self.memtable)      
            if size >= self.max_entries:
                self.flush()
            return True
        return False
        
    def contains(self, word): 
        word = unicodedata.normalize("NFC",word)
        if word in self.memtable:
            return not self.memtable[word]
        for number, path, sparse in reversed(self.segments):
            r = self._lookup(path, sparse, word)
            if r is not None:
                return not r
        return False
        
    
    def _lookup(self, path, sparse, word):
        keys = [w for w,_ in sparse]
        pos = bisect.bisect_right(keys,word) - 1
        if pos < 0: return None
        offset = sparse[pos][1]
        
        for off, w, deleted in Storage(path).records(offset):
            self.records_read+=1
            if w == word: return deleted
            if w > word: return None
        return None
        
    def flush(self): 
        
        if not self.memtable:
            return
        
        if not self.segments:
            number = 1
        else:
            number = self.segments[-1][0] + 1
            

        name = f"sorted-{number:06d}.log"
        path = os.path.join(self.folder,name)
        sparse = []   
        segment = Storage(path)

        
        for i, word in enumerate(sorted(self.memtable)):
            deleted = self.memtable[word]    
            offset = segment.append(word, deleted)   
            if i % self.sparse_every == 0:
                sparse.append((word,offset))
        self.segments.append((number, path, sparse))
        
        if os.path.exists(self.wal.filename):
            os.remove(self.wal.filename)
        self.memtable.clear()
        