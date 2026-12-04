import os
import re

from storage import Storage

SEGMENT_SHIFT = 32
LOCAL_MASK = (1 << SEGMENT_SHIFT) - 1
# segment-000001.log, or segment-000001-000004.log after a merge
SEGMENT_NAME = re.compile(r"^segment-(\d{6})(?:-(\d{6}))?\.log$")


class SegmentedStorage:
    def __init__(self, folder="data.log", max_segment_bytes=1024 * 1024):
        self.folder = folder
        self.max_segment_bytes = max_segment_bytes
        self.records_read = 0
        os.makedirs(self.folder, exist_ok=True)
        self.segments = self._load_segments()   # sorted list of (first, last, name)
        self.active = self._find_active()       # number of the open segment, or None

    def _load_segments(self):
        segments = []
        
        for name in os.listdir(self.folder):
            m = SEGMENT_NAME.match(name)
            if m:
                first = int(m.group(1))
                if m.group(2) is None:
                    last = first
                else:
                    last = int(m.group(2))
                segments.append((first, last, name))
                
        return sorted(segments)
        

    def _find_active(self):

        if not self.segments:
            return None
        
        first, last, name = self.segments[-1]
        path = os.path.join(self.folder, name)
        size = os.path.getsize(path)

        
        if first == last and size < self.max_segment_bytes:
            return first
        
        else:
            return None

    def append(self, word, deleted=False):

        if self.active is None:
            if not self.segments:
                new_num = 1
            else:
                new_num = self.segments[-1][1] + 1
            seg_num = new_num
        else:
            seg_num = self.active
    
        name = f"segment-{seg_num:06d}.log"
        path = os.path.join(self.folder, name)
        local_offset = Storage(path).append(word,deleted)
        
        if self.active is None:
            self.segments.append((seg_num, seg_num, name))
            self.active = seg_num
        
        
        size = os.path.getsize(path)
        
        if size >= self.max_segment_bytes:
            self.active = None

        return (seg_num - 1) << SEGMENT_SHIFT | local_offset
        

    def read(self, offset):
         
        number = (offset >> SEGMENT_SHIFT) + 1
        local = offset & LOCAL_MASK
        
        for first, last, name in self.segments:
            if first <= number <= last :
                path = os.path.join(self.folder, name)
                word = Storage(path).read(local)
                self.records_read+=1
                return word
        raise ValueError(f"no segment holds offset {offset}")


    def records(self):
        
        for first, last, name in self.segments:
            path = os.path.join(self.folder, name)
            for local, word, deleted in Storage(path).records():
                offset = (first - 1) << SEGMENT_SHIFT | local
                self.records_read+=1
                yield(offset, word, deleted)                            
        
