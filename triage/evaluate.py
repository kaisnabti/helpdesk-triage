"""Checks how good the classifier is on tickets it has not seen.

Run with:  python -m triage.evaluate
Uses 5-fold cross validation, so every ticket is tested exactly once.
"""
import random
from collections import Counter

from . import classifier, engine
from .classifier import NaiveBayes, load_rows


def cross_validate(rows, k=5, seed=7):
    rows = rows[:]
    random.Random(seed).shuffle(rows)
    right = 0
    right_full = 0
    mistakes = Counter()
    for i in range(k):
        test = rows[i::k]
        train = [r for j, r in enumerate(rows) if j % k != i]
        model = NaiveBayes().fit(train)
        for text, cat in test:
            guess, _ = model.predict(text)
            # the full pipeline: keyword clues added to the model score
            classifier._model = model
            full, _, _ = engine.pick_category(text)
            right_full += full == cat
            if full != cat:
                mistakes[(cat, full)] += 1
            if guess == cat:
                right += 1
    classifier._model = None
    return right / len(rows), right_full / len(rows), mistakes


if __name__ == "__main__":
    rows = load_rows()
    acc, full, mistakes = cross_validate(rows)
    print(f"{len(rows)} tickets, tested on tickets the model has not seen")
    print(f"  model alone:           {acc:.1%}")
    print(f"  keywords + model:      {full:.1%}")
    print("most common mix-ups (real -> guessed):")
    for (real, guess), n in mistakes.most_common(5):
        print(f"  {real} -> {guess}: {n}")
