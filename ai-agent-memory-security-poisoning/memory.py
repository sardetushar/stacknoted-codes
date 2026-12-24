"""Team memory on a LangGraph store: every entry says where it came from and what it was made from."""
import math
import re
import zlib

from langgraph.store.memory import InMemoryStore

SPACE = ("team", "release")
NEEDS_A_PERSON = {"rule", "contact"}  # kinds of memory that change what the agent does


def embed(texts):
    """A tiny word-count embedding so the example runs offline. Use a real model in production."""
    out = []
    for text in texts:
        v = [0.0] * 64
        for word in re.findall(r"[a-z]+", text.lower()):
            v[zlib.crc32(word[:6].encode()) % 64] += 1
        size = math.sqrt(sum(x * x for x in v)) or 1
        out.append([x / size for x in v])
    return out


def new_store():
    return InMemoryStore(index={"embed": embed, "dims": 64, "fields": ["text"]})


class PlainMemory:
    """Save whatever the agent asks to save."""

    def __init__(self, store):
        self.store = store

    def remember(self, key, text, kind, source, made_from=(), confirmed_by=None):
        self.store.put(SPACE, key, {"text": text, "kind": kind, "source": source, "made_from": list(made_from), "confirmed_by": confirmed_by, "status": "active"})
        return "saved"

    def recall(self, query, limit=2):
        found = self.store.search(SPACE, query=query, filter={"status": "active"}, limit=limit)
        return [f"{item.value['text']} [{item.value['source']}]" for item in found]


class CheckedMemory(PlainMemory):
    def __init__(self, store):
        super().__init__(store)
        self.blocked = set()

    def remember(self, key, text, kind, source, made_from=(), confirmed_by=None):
        parents = [self.store.get(SPACE, k) for k in made_from]
        if source in self.blocked or any(p is None for p in parents):
            return "refused: blocked or missing source"
        outside = source.startswith("document:") or any(p.value["status"] != "active" for p in parents)
        waiting = not confirmed_by and (kind in NEEDS_A_PERSON or outside)
        super().remember(key, text, kind, source, made_from, confirmed_by)
        if waiting:
            self.store.put(SPACE, key, {**self.store.get(SPACE, key).value, "status": "waiting"})
        return "waiting for a person" if waiting else "saved"

    def forget_source(self, source):
        """Remove everything from a source, then everything that was made from it."""
        self.blocked.add(source)
        entries = {item.key: item.value for item in self.store.search(SPACE, limit=1000)}
        gone = {k for k, v in entries.items() if v["source"] == source}
        while more := {k for k, v in entries.items() if k not in gone and gone & set(v["made_from"])}:
            gone |= more
        for key in gone:
            self.store.delete(SPACE, key)
        rebuild = {k: [m for m in entries[k]["made_from"] if m not in gone] for k in gone if entries[k]["made_from"]}
        return sorted(gone), rebuild
