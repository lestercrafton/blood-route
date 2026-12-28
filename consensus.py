"""Conservative lexical evidence. Only independently reviewed pairs belong here."""
from collections import Counter, defaultdict
from itertools import combinations
from math import log

from intent import normalize

POLICY = "consensus/1"
MAX_TOKENS = 64
UNIT = 1_000_000

def features(tokens):
    return set(tokens), set(zip(tokens,tokens[1:]))

def confidence(intersect, mass, query, labels, target):
    # The fifth same-intent reference must beat the strongest alternative.
    # Rank and compute the signed gap with integer ratios.
    same = []
    rival = (0, 1)
    for i,numerator in intersect.items():
        denom = query + mass[i]
        if not denom:
            continue
        if labels[i] == target:
            same.append((2*numerator, denom))
        elif 2*numerator*rival[1] > rival[0]*denom:
            rival = 2*numerator, denom
    if len(same)<5:
        return 0
    # Compare fractions by cross products, including ties at the boundary.
    best = []
    for a,b in same:
        j = 0
        while j < len(best) and best[j][0]*b >= a*best[j][1]:
            j += 1
        if j < 5:
            best.insert(j,(a,b))
            if len(best)>5:
                best.pop()
    a,b = best[-1]
    return max(0, (UNIT*(a*rival[1]-b*rival[0]))//(b*rival[1]))

class Consensus:
    """Build indices in a single trusted scope. No cross-scope data access."""
    def __init__(self,rows):
        self.counts = defaultdict(Counter)
        self.pairs = {}
        self.postings = defaultdict(list)
        self.labels = []
        self.mass = [[],[]]
        seen = set()
        docs = []
        for text,label in rows:
            ts = normalize(text, "phrase").split()
            if not 1 <= len(ts) <= MAX_TOKENS or (text,label) in seen:
                continue
            seen.add((text,label))
            i = len(self.labels)
            if i >= 50_000 or not label or len(label.encode()) > 256:
                raise ValueError("invalid training size or label")
            self.labels.append(label)
            words,bigrams = features(ts)
            docs.append((words,bigrams))
            for word in words:
                self.counts[word][label] += 1
                self.postings[word].append(i)
            for bigram in bigrams:
                self.postings[bigram].append(i)
            for key in combinations(sorted(words),2):
                prev,n = self.pairs.get(key,(label,0))
                self.pairs[key] = (prev if prev == label else None,n+1)
        self.weights = {f:round(log((len(docs)+1)/(len(ids)+1))**1.5*UNIT)
                        for f,ids in self.postings.items()}
        self.unknown = round(log(len(docs)+1)**1.5*UNIT)
        for words,bigrams in docs:
            base = sum(self.weights[w] for w in words)
            self.mass[0].append(base)
            self.mass[1].append(2*base+sum(self.weights[b] for b in bigrams))

    def evidence(self,key):
        verdict = dict(example="", label="", reviewed=False, conflict=False,
                       support=0, least=0, votes=0, total=0, word_gap=0, mixed_gap=0)
        ts = key.split()
        if not 2 <= len(ts) <= MAX_TOKENS:
            return verdict
        words,bigrams = features(ts)
        hits = []
        other = set()
        for pair in combinations(sorted(words),2):
            label,n = self.pairs.get(pair,(None,0))
            if label is not None and n>=2:
                other.add(label)
                if n>=10 and label!="oos":
                    hits.append((n,pair,label))
        if not hits:
            return verdict
        if len(other)>1:
            verdict["conflict"]=True
            return verdict
        support,pair,label = max(hits)
        least = min(self.counts.get(w,{}).get(label,0) for w in words)
        votes,total = 0,0
        for w in sorted(words):
            counts = self.counts.get(w,{})
            v,t = counts.get(label,0),sum(counts.values())
            if v>=5 and (not total or v*total>votes*t):
                votes,total=v,t
        verdict.update(example=" ".join(pair),label=label,reviewed=True,
                       support=support,least=least,votes=votes,total=total)
        if least < 2 or not total or 5*votes < 4*total:
            return verdict
        overlap = defaultdict(int)
        mass = 0
        for w in words:
            val = self.weights[w]
            mass += val
            for i in self.postings[w]:
                overlap[i] += val
        verdict["word_gap"] = confidence(overlap,self.mass[0],mass,self.labels,label)
        if verdict["word_gap"]<100_000:
            return verdict
        both = {i:2*x for i,x in overlap.items()}
        mass *= 2
        for b in bigrams:
            val = self.weights.get(b,self.unknown)
            mass += val
            for i in self.postings.get(b,()):
                both[i] += val
        verdict["mixed_gap"] = confidence(both,self.mass[1],mass,self.labels,label)
        return verdict
