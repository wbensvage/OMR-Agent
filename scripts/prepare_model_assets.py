"""Fetch explicitly selected, pinned public model files and verify HF LFS SHA256."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import time

from omr_agent.config import paths

MODELS = {
    "copista": [
        ("kobimusic/copista-28m", "44464d11234a22ba23634ec8eb1e31e3b012021a",
         ["evidence-2m.pt", "small/v7_obj-recall-30m_best.pt", "LICENSE", "NOTICE"]),
        ("kobimusic/copista-2m", "c37d89e1e52edc95c1a73bda0aea5f2f71a9c763",
         ["small/v7_obj-recall_best.pt"]),
    ],
    "rokot": [
        ("rokotmidi/rokot-omr-2b", "7add305aade6fb3a64ad4dde77d410fa68381089",
         ["model.safetensors", "config.json", "generation_config.json", "processor_config.json",
          "tokenizer.json", "tokenizer_config.json", "chat_template.jinja", "README.md"]),
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=MODELS)
    ap.add_argument("--download", action="store_true")
    args = ap.parse_args()
    root = Path(paths()["weights_root"]) / args.model
    root.mkdir(parents=True, exist_ok=True)
    records = []
    for repo, revision, names in MODELS[args.model]:
        url = f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true"
        with urllib.request.urlopen(url, timeout=30) as response:
            meta = json.load(response)
        files = {r["rfilename"]: r for r in meta["siblings"]}
        for name in names:
            info = files[name]
            expected = info.get("lfs", {}).get("sha256")
            dest = root / name
            record = {"repo": repo, "revision": revision, "file": name,
                      "bytes": info["size"], "expected_sha256": expected}
            print(json.dumps(record), flush=True)
            if args.download:
                if dest.exists() and dest.stat().st_size == info["size"]:
                    with dest.open('rb') as source:
                        digest = hashlib.file_digest(source,'sha256').hexdigest()
                    if expected and digest != expected:
                        raise ValueError(f"Existing file checksum mismatch: {dest}")
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    temporary = dest.with_suffix(dest.suffix + ".partial")
                    for attempt in range(6):
                        offset = temporary.stat().st_size if temporary.exists() else 0
                        if offset == info['size']:
                            if temporary.stat().st_size == info['size']:
                                break
                            print(f'incomplete response: {temporary.stat().st_size}/{info["size"]}; resume',flush=True)
                        request=urllib.request.Request(f"https://huggingface.co/{repo}/resolve/{revision}/{name}?download=true",
                                                       headers={'Range':f'bytes={offset}-'} if offset else {})
                        try:
                            with urllib.request.urlopen(request, timeout=60) as response:
                                append=offset > 0 and response.status == 206
                                with temporary.open('ab' if append else 'wb') as output:
                                    progress=output.tell()
                                    while chunk := response.read(1024*1024):
                                        output.write(chunk)
                                        if output.tell()-progress >= 64*1024*1024:
                                            print(f'{name}: {output.tell()}/{info["size"]}',flush=True)
                                            progress=output.tell()
                            break
                        except Exception as error:
                            print(f'retry {attempt+1}: {error}',flush=True)
                            if attempt == 5:
                                raise
                            time.sleep(2)
                    with temporary.open('rb') as source:
                        digest=hashlib.file_digest(source,'sha256').hexdigest()
                    if temporary.stat().st_size != info["size"] or (expected and digest != expected):
                        raise ValueError(f"Download verification failed: {name}")
                    temporary.replace(dest)
                record["sha256"] = digest
            records.append(record)
    (root / "SHA256.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
