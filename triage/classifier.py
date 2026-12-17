"""Small naive Bayes text classifier, written from scratch.

Nothing fancy: word features with rough stemming, Laplace smoothing,
log probabilities. It trains in a few milliseconds on the sample data.
"""
import csv
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "tickets.csv"

# words that say nothing about the type of problem
STOP = set("""a an the i my me we our you your it its is are was am be been to of in on at
for and or but with from this that these there not no so as by if when can could will would
please need needs thanks thank hi hello have has had do does did get got up out all any just
after before since every says say said keep keeps very""".split())


def stem(w):
    # very rough: "printing", "printed", "printers" all become "print"
    for end in ("ing", "ers", "er", "ed", "es", "s"):
        if w.endswith(end) and len(w) - len(end) >= 4:
            return w[: -len(end)]
    return w


def tokens(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def load_rows(path=DATA):
    with open(path, newline="", encoding="utf-8") as f:
        return [(r["text"], r["category"]) for r in csv.DictReader(f)]


class NaiveBayes:
    def __init__(self):
        self.word_counts = defaultdict(Counter)   # category -> word -> count
        self.doc_counts = Counter()               # category -> number of tickets
        self.vocab = set()

    def fit(self, rows):
        for text, cat in rows:
            self.doc_counts[cat] += 1
            for t in tokens(text):
                self.word_counts[cat][t] += 1
                self.vocab.add(t)
        return self

    def scores(self, text):
        total_docs = sum(self.doc_counts.values())
        v = len(self.vocab)
        out = {}
        for cat in self.doc_counts:
            total_words = sum(self.word_counts[cat].values())
            s = math.log(self.doc_counts[cat] / total_docs)
            for t in tokens(text):
                if t in self.vocab:      # unknown words are ignored
                    s += math.log((self.word_counts[cat][t] + 1) / (total_words + v))
            out[cat] = s
        return out

    def predict(self, text):
        """Returns (category, confidence between 0 and 1)."""
        sc = self.scores(text)
        best = max(sc, key=sc.get)
        # turn log scores into probabilities
        m = max(sc.values())
        exp = {c: math.exp(s - m) for c, s in sc.items()}
        conf = exp[best] / sum(exp.values())
        return best, conf


_model = None


def get_model():
    global _model
    if _model is None:
        _model = NaiveBayes().fit(load_rows())
    return _model
