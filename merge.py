import json
import os
import re

from storage import Storage

SEGMENT_NAME = re.compile(r"^segment-(\d{6})(?:-(\d{6}))?\.log$")


def parse_segment_name(name):
    m = SEGMENT_NAME.match(name)
    if not m:
        return None
    first = int(m.group(1))
    last = int(m.group(2)) if m.group(2) else first
    return (first, last)


def generation(first, last):
    count = last - first + 1
    if count < 1:
        raise ValueError("Invalid segment range")

    gen = 0
    while count > 1:
        if count % 2 != 0:
            raise ValueError("Segment count must be a power of 2")
        count //= 2
        gen += 1
    return gen


def merge_files(folder, older, newer, keep_tombstones):
    first_a, _ = parse_segment_name(older)
    _, last_b = parse_segment_name(newer)

    last_records = {}
    for name in (older, newer):
        path = os.path.join(folder, name)
        for _, word, deleted in Storage(path).records():
            last_records.pop(word, None)
            last_records[word] = deleted

    new_name = f"segment-{first_a:06d}-{last_b:06d}.log"
    tmp_path = os.path.join(folder, new_name + ".tmp")
    target_path = os.path.join(folder, new_name)

    with open(tmp_path, "wb") as f:
        for word, deleted in last_records.items():
            if not deleted or keep_tombstones:
                record = {"word": word, "deleted": deleted}
                line = json.dumps(record, ensure_ascii=False) + "\n"
                f.write(line.encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())

    os.replace(tmp_path, target_path)
    os.remove(os.path.join(folder, older))
    os.remove(os.path.join(folder, newer))
    return new_name


def cleanup(folder):
    if not os.path.exists(folder):
        return

    segments = []
    for name in os.listdir(folder):
        if name.endswith(".tmp"):
            os.remove(os.path.join(folder, name))
        else:
            rng = parse_segment_name(name)
            if rng:
                segments.append((rng[0], rng[1], name))

    for first_a, last_a, name_a in segments:
        covered = False
        for first_b, last_b, name_b in segments:
            if name_a != name_b and first_b <= first_a and last_a <= last_b:
                covered = True
        if covered:
            os.remove(os.path.join(folder, name_a))