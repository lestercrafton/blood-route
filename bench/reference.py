"""Independent, standard-library reference for the conservative lexical rule.

predict(training, texts) returns one string per request. An empty string
means abstention. Each reviewed training pair contributes at most once.
The two overlap comparisons use only integers after rounding feature weights.
"""
from collections import Counter, defaultdict
from itertools import combinations
from math import log
import re


def _words(text):
    # Explicit ASCII matching avoids Unicode case folding into ASCII.
    return tuple(piece.lower() for piece in re.findall("[A-Za-z0-9]+", text))


def _index(training):
    labels = []
    words = defaultdict(Counter)
    pairs = defaultdict(Counter)
    postings = defaultdict(list)
    for text, label in dict.fromkeys((s, y) for s, y in training):
        tokens = _words(text)
        if not 1 <= len(tokens) <= 64:
            continue
        doc = len(labels)
        labels.append(label)
        unique = sorted(set(tokens))
        for word in unique:
            words[word][label] += 1
            postings[word].append(doc)
        for pair in combinations(unique, 2):
            pairs[pair][label] += 1
        for bigram in set(zip(tokens, tokens[1:])):
            postings[bigram].append(doc)

    def weight(df):
        return round(log((len(labels) + 1) / (df + 1)) ** 1.5 * 1_000_000)

    # Plain words and ordered bigrams have disjoint key types.
    weights = {k: weight(len(ids)) for k, ids in postings.items()}
    totals = ([0] * len(labels), [0] * len(labels))
    for term, ids in postings.items():
        row = totals[int(isinstance(term, tuple))]
        w = weights[term]
        for i in ids:
            row[i] += w
    both = [2 * a + b for a, b in zip(*totals)]
    return labels, words, pairs, postings, weights, weight(0), totals[0], both


def _anchor(unique, words, pairs):
    candidate = ""
    sufficient = False
    for pair in combinations(unique, 2):
        votes = pairs.get(pair)
        if not votes or len(votes) != 1:
            continue
        label, n = next(iter(votes.items()))
        if n >= 2:
            if label == "oos" or (candidate and label != candidate):
                return ""
            candidate = label
            sufficient |= n >= 10
    if not sufficient:
        return ""
    distinctive = False
    for word in unique:
        votes = words.get(word, {})
        n = votes.get(candidate, 0)
        if n < 2:
            return ""
        if n >= 5 and 5 * n >= 4 * sum(votes.values()):
            distinctive = True
    return candidate if distinctive else ""


def _passes(labels, candidate, shared, train_mass, query_mass):
    # Find the highest rival score 2*intersection/(train_mass+query_mass).
    # Zero shared weight gives score zero, including an empty denominator.
    best_num, best_den = 0, 1
    targets = []
    for i, label in enumerate(labels):
        if not shared[i]:
            continue
        num = 2 * shared[i]
        den = train_mass[i] + query_mass
        if label == candidate:
            targets.append((num, den))
        elif num * best_den > best_num * den:
            best_num, best_den = num, den

    # At least five winning rows must independently clear best rival + 1/10.
    count = 0
    for num, den in targets:
        if 10 * num * best_den >= (10 * best_num + best_den) * den:
            count += 1
            if count == 5:
                return True
    return False


def _predict_one(index, text):
    labels, words, pairs, postings, weights, unknown, unigram_mass, combined_mass = index
    tokens = _words(text)
    if not 2 <= len(tokens) <= 64:
        return ""
    unique = sorted(set(tokens))
    candidate = _anchor(unique, words, pairs)
    if not candidate:
        return ""

    shared = [0] * len(labels)
    query_mass = 0
    for word in unique:
        w = weights[word]
        query_mass += w
        for i in postings[word]:
            shared[i] += w
    if not _passes(labels, candidate, shared, unigram_mass, query_mass):
        return ""

    shared = [2 * n for n in shared]
    query_mass *= 2
    for bigram in set(zip(tokens, tokens[1:])):
        w = weights.get(bigram, unknown)
        query_mass += w
        for i in postings.get(bigram, ()):
            shared[i] += w
    if _passes(labels, candidate, shared, combined_mass, query_mass):
        return candidate
    return ""


def predict(training, texts):
    index = _index(training)
    return [_predict_one(index, text) for text in texts]
