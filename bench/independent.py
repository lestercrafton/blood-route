"""Pinned external evaluation corpora. Offline by default, with opt-in HTTPS fetch.

Credit, licensing and split definitions are in INDEPENDENT.md. No examples
or model data ship with this module. Each corpus gets its own training index.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import urllib.error
import urllib.request

MASSIVE_URL = ("https://amazon-massive-nlu-dataset.s3.amazonaws.com/"
               "amazon-massive-dataset-1.1.tar.gz")
MASSIVE_SHA = "4cba5faa11c71437928e17cb1b9b3d8b8e727e7ea363a3a9a8045e19c0491577"
ENGLISH_SHA = "c70f75c6a543a26e249ec383df67733ad9b1066f6c0406c2e04a3f03356e407e"
SNIPS_URL = ("https://raw.githubusercontent.com/sonos/nlu-benchmark/"
             "b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines/")
SNIPS_FILES = {
    "train_AddToPlaylist_full.json": "fee1b4645352e70ed8a40f1f87c3b53fc3bf75f8ebc82252a22b82c107e75b01",
    "validate_AddToPlaylist.json": "14cc9ee49ae477b1452632a6e835498cf4c32da397b16967c82abb3e50403e83",
    "train_BookRestaurant_full.json": "7677e82cd6e9a8191f0a4502568c786278c984900b4796d3628e46f1abf73ef4",
    "validate_BookRestaurant.json": "4f7258ccc768b777b2eb8916532db9aa50dbd058ddf1ffb0dc59218963e7442a",
    "train_GetWeather_full.json": "86f414b2ad8a993134d85d16e25e5d337beae47cef993c0af2a5f440405c60f6",
    "validate_GetWeather.json": "60c095e193655d6ca92be220fed3926ca25e18cd70c85664145efe25d80993af",
    "train_PlayMusic_full.json": "901ddbe9781d1fdb8196e789c543f80df3d29ca6e237da64947905adcc0312e4",
    "validate_PlayMusic.json": "922212775e26259d5bffeaf79b6048d070ca017d229df00b2cc9800f71c75d20",
    "train_RateBook_full.json": "bb43e4b74134300d5766f6b420d0357a63402987a225f6dc92c806c9c040ce04",
    "validate_RateBook.json": "c1f8b4114da0bb5e8afd78a8062766e18b2eabb0e717539598db01b09d04619b",
    "train_SearchCreativeWork_full.json": "87b3432de48c71c205aa5238b41d9e3f2d70bdfcd0bea2427544fb9e4bd5e5bb",
    "validate_SearchCreativeWork.json": "8a5e830eddb185d3e4a9d27ded140a145d04766bdce0e58834676ede32d13e77",
    "train_SearchScreeningEvent_full.json": "5447e9440c02e2fb08c3ae16b9f58a4d1332b4bc77fd34691402b02aa4399765",
    "validate_SearchScreeningEvent.json": "81e1445713e03c7c3e615353c5f3fee05f369fe9834100b9b9735900a96b9498",
}


def _verify(raw, digest, source):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {source}")


def _read(directory, name, digest):
    raw = (Path(directory) / name).read_bytes()
    _verify(raw, digest, name)
    return raw


def _download(url, path, digest):
    if path.exists():
        _verify(path.read_bytes(), digest, path.name)
        return
    try:
        with urllib.request.urlopen(url, timeout=90) as r:
            raw = r.read(64 * 1024 * 1024)
    except urllib.error.URLError:
        # Use an existing OS trust store if Python lacks local CA roots.
        raw = subprocess.check_output(["curl", "-q", "-fsS", "--proto", "=https",
                                       "--max-time", "90", url])
    _verify(raw, digest, path.name)
    with path.open("xb") as f:
        f.write(raw)


def fetch(directory):
    """Download missing public data only, then verify against embedded hashes."""
    dest = Path(directory)
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    _download(MASSIVE_URL, dest / "massive.tar.gz", MASSIVE_SHA)
    for name, digest in SNIPS_FILES.items():
        intent = name.split("_")[1].split(".")[0]
        _download(f"{SNIPS_URL}{intent}/{name}", dest / name, digest)


def _massive(directory):
    archive = Path(directory) / "massive.tar.gz"
    _verify(archive.read_bytes(), MASSIVE_SHA, archive.name)
    with tarfile.open(archive, "r:gz") as tar:
        # Read one ordinary data member in memory. Never extract archive paths.
        member = tar.getmember("1.1/data/en-US.jsonl")
        if not member.isfile() or member.size > 32 * 1024 * 1024:
            raise ValueError("invalid en-US member")
        raw = tar.extractfile(member).read()
    _verify(raw, ENGLISH_SHA, member.name)
    rows = {"train": [], "test": []}
    for line in raw.splitlines():
        obj = json.loads(line)
        part = obj["partition"]
        if part in rows:
            rows[part].append((obj["utt"], obj["intent"]))
    if (len(rows["train"]), len(rows["test"])) != (11514, 2974):
        raise ValueError("unexpected MASSIVE splits")
    return rows["train"], rows["test"]


def _snips(directory):
    train, held_out = [], []
    for name, digest in SNIPS_FILES.items():
        encoding = "latin-1" if name == "train_PlayMusic_full.json" else "utf-8"
        examples = json.loads(_read(directory, name, digest).decode(encoding))
        target = train if name.startswith("train_") else held_out
        for label, rows in examples.items():
            for row in rows:
                target.append(("".join(d["text"] for d in row["data"]), label))
    if (len(train), len(held_out)) != (13784, 700):
        raise ValueError("unexpected Snips splits")
    # Mix the source's per-label files into a deterministic, text-based order.
    held_out.sort(key=lambda pair: hashlib.sha256(pair[0].encode("utf-8")).digest())
    return train, held_out


def datasets(directory):
    """(name, split, training pairs, evaluation pairs). No development rows."""
    yield "massive_en_us", "test", *_massive(directory)
    yield "snips", "test", *_snips(directory)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    if args.fetch:
        fetch(args.data)
    for dataset, split, training, queries in datasets(args.data):
        print(f"{dataset} {len(training)} training rows, {len(queries)} held-out rows")
