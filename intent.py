"""Host-side candidate selection for a *single trusted scope* of reviewed intents.

Train only on independently vetted (utterance, intent) pairs. Never use an
agent's own answers as evidence. Reserve "oos" for out-of-scope examples.
Inputs, scopes, freshness and action permissions remain the host's responsibility.
"""
import re
from collections import Counter, defaultdict

MODES = ("exact", "fold", "phrase")
SUPPORT = 15
_SPACE = " \t\r\n"
_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


class IntentIndex(dict):
    """Read-only by convention. Retains its mode to catch crossed indexes."""
    def __init__(self, mode):
        super().__init__()
        self.mode = mode


def _check(value, limit):
    if not isinstance(value, str) or not value or len(value.encode("utf-8")) > limit:
        raise ValueError(f"expected a nonempty string of at most {limit} bytes")


def normalize(text, mode):
    """Python equivalent of the Blood key operation. Empty keys cannot match."""
    if mode not in MODES:
        raise ValueError("unsupported mode")
    _check(text, 4096)
    if mode == "exact":
        return text
    if mode == "fold":
        result = re.sub(r"[ \t\r\n]+", " ", text.translate(_LOWER))
        return result.lstrip(_SPACE).rstrip(_SPACE + ".!?")
    return " ".join(re.findall(r"[a-z0-9]+", text.translate(_LOWER)))


def _keys(key, mode):
    if mode != "phrase":
        if key:
            yield key
        return
    tokens = key.split(" ")
    for i in range(len(tokens) - 3):
        yield " ".join(tokens[i:i + 4])


def build_index(rows, mode):
    """Map each candidate key to (label, support, conflict).

    Repeated copies of an identical training pair count once. For phrase mode,
    allow only unanimous four-word rules with 15+ distinct supporting texts.
    Mixed-label or out-of-scope phrases can never nominate a label. In exact
    and fold modes, ambiguous examples trigger a conflict on lookup.
    """
    if mode not in MODES:
        raise ValueError("unsupported mode")
    if not hasattr(rows, "__iter__"):
        raise ValueError("expected an iterable of reviewed examples")
    counts = defaultdict(Counter)
    seen = set()
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            raise ValueError("expected (text, label) pairs")
        text, label = row
        _check(label, 256)
        normalized = normalize(text, mode)
        if (text, label) in seen:
            continue
        seen.add((text, label))
        for key in set(_keys(normalized, mode)):
            counts[key][label] += 1
    index = IntentIndex(mode)
    for key, votes in counts.items():
        label, n = next(iter(votes.items()))
        if len(votes) != 1:
            if mode != "phrase":
                index[key] = ("", sum(votes.values()), True)
        elif label != "oos" and (mode != "phrase" or n >= SUPPORT):
            index[key] = (label, n, False)
    return index


def lookup(index, key, mode):
    """Build the four candidate fields for a Blood route request, given its key.

    The example in fold mode is a canonical key. The phrase example is the
    first matched rule in input order. Distinct matching labels force review.
    """
    if mode not in MODES or not isinstance(index, IntentIndex) or index.mode != mode:
        raise ValueError("index and mode must match")
    _check(key, 4096)
    hit = {"example": "", "label": "", "reviewed": False, "conflict": False}
    for candidate in _keys(key, mode):
        if candidate not in index:
            continue
        label, _, conflict = index[candidate]
        if conflict or (hit["reviewed"] and label != hit["label"]):
            return {"example": "", "label": "", "reviewed": False, "conflict": True}
        if not hit["reviewed"]:
            hit = {"example": candidate, "label": label, "reviewed": True, "conflict": False}
    return hit
