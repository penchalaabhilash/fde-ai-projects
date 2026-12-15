"""Lightweight retrieval over markdown runbooks.

Ranking is BM25 (lexical keyword scoring), not embeddings. It needs no API key, no network
and no extra dependency, which keeps the pipeline free to run. The interface (`retrieve`)
is small on purpose so an embedding-based retriever can replace it later.
"""
import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

DEFAULT_RUNBOOK_DIR = Path(__file__).resolve().parents[2] / "runbooks"

STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the this to was were "
    "with while after before than then not no".split()
)

K1 = 1.5
B = 0.75
MIN_SCORE = 3.5  # below this a match is treated as noise (tuned on the bundled runbooks)


@dataclass(frozen=True)
class Chunk:
    runbook: str  # title (H1)
    section: str  # section heading (H2)
    source: str  # "file.md#Section"
    text: str
    body: str = ""  # section text without the title prefix


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


def tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 1]


def load_chunks(runbook_dir: Path) -> List[Chunk]:
    chunks: List[Chunk] = []
    for path in sorted(Path(runbook_dir).glob("*.md")):
        title = path.stem.replace("_", " ")
        section = "Overview"
        lines: List[str] = []

        def flush() -> None:
            body = "\n".join(lines).strip()
            if body:
                chunks.append(Chunk(title, section, f"{path.name}#{section}", f"{title}. {section}. {body}", body))

        for line in path.read_text().splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                flush()
                section, lines = line[3:].strip(), []
            else:
                lines.append(line)
        flush()
    return chunks


class Index:
    def __init__(self, chunks: List[Chunk]):
        self.chunks = chunks
        self.docs = [Counter(tokenize(c.text)) for c in chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_len = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        doc_freq: Counter = Counter()
        for doc in self.docs:
            doc_freq.update(doc.keys())
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - df + 0.5) / (df + 0.5)) for t, df in doc_freq.items()}

    def search(self, query: str, k: int = 3, min_score: float = MIN_SCORE) -> List[Hit]:
        terms = set(tokenize(query))
        hits: List[Hit] = []
        for chunk, doc, length in zip(self.chunks, self.docs, self.lengths):
            score = 0.0
            for term in terms:
                tf = doc.get(term, 0)
                if not tf:
                    continue
                norm = tf + K1 * (1 - B + B * length / self.avg_len)
                score += self.idf[term] * tf * (K1 + 1) / norm
            if score >= min_score:
                hits.append(Hit(chunk, round(score, 2)))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:k]


@lru_cache(maxsize=4)
def _index_for(runbook_dir: str) -> Index:
    return Index(load_chunks(Path(runbook_dir)))


def retrieve(query: str, k: int = 3) -> List[Hit]:
    """Top runbook chunks for a free-text query. RUNBOOK_DIR overrides the bundled runbooks."""
    runbook_dir = os.environ.get("RUNBOOK_DIR", str(DEFAULT_RUNBOOK_DIR))
    return _index_for(runbook_dir).search(query, k=k)


def top_runbook(hits: List[Hit]) -> str:
    """Title of the runbook that owns the best-scoring chunk, or '' when nothing matched."""
    return hits[0].chunk.runbook if hits else ""


def runbook_plan(hits: List[Hit]) -> Optional[dict]:
    """Title and first listed mitigation of the best-matching runbook, or None.

    Used by mock reasoning so its answer agrees with the runbook that was cited.
    """
    if not hits:
        return None
    runbook_dir = os.environ.get("RUNBOOK_DIR", str(DEFAULT_RUNBOOK_DIR))
    title = hits[0].chunk.runbook
    for chunk in _index_for(runbook_dir).chunks:
        if chunk.runbook == title and chunk.section.lower() == "mitigation":
            for line in chunk.body.splitlines():
                if line.startswith("- "):
                    return {"title": title, "action": line[2:].strip(), "score": hits[0].score}
    return None
