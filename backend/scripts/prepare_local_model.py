"""Download the public MIT-licensed BGE-M3 weights to backend/local-data only."""
import hashlib
import json
from pathlib import Path
import httpx

MODEL_ID = "BAAI/bge-m3"
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
NAMES = {"config.json", "pytorch_model.bin", "tokenizer.json", "tokenizer_config.json",
         "special_tokens_map.json", "sentencepiece.bpe.model", "modules.json",
         "sentence_bert_config.json", "config_sentence_transformers.json", "1_Pooling/config.json"}
root = Path(__file__).resolve().parents[1] / "local-data" / "models" / "bge-m3"
root.mkdir(parents=True, exist_ok=True)
with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(120, connect=30)) as client:
    info = client.get(f"https://huggingface.co/api/models/{MODEL_ID}/revision/{REVISION}?blobs=true")
    info.raise_for_status()
    files = {entry["rfilename"]: entry for entry in info.json()["siblings"] if entry["rfilename"] in NAMES}
    if set(files) != NAMES:
        raise ValueError("The pinned model file list is incomplete")
    verified = {}
    for name, entry in sorted(files.items()):
        target = root / name
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError("Unexpected model path")
        target.parent.mkdir(parents=True, exist_ok=True)
        expected_size = entry["size"]
        expected_hash = entry.get("lfs", {}).get("sha256")
        if target.is_file() and target.stat().st_size == expected_size:
            with target.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if not expected_hash or digest == expected_hash:
                verified[name] = digest
                print(f"{name}: already verified", flush=True)
                continue
        partial = target.with_name(target.name + ".part")
        offset = partial.stat().st_size if partial.exists() else 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        with client.stream("GET", f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}", headers=headers) as response:
            response.raise_for_status()
            append = offset and response.status_code == 206
            if not append:
                offset = 0
            last_report = offset
            with partial.open("ab" if append else "wb") as stream:
                for chunk in response.iter_bytes(1024 * 1024):
                    stream.write(chunk)
                    offset += len(chunk)
                    if offset - last_report >= 128 * 1024 * 1024:
                        print(f"{name}: {offset // (1024 * 1024)} MiB", flush=True)
                        last_report = offset
        if partial.stat().st_size != expected_size:
            raise ValueError("Model download length mismatch")
        with partial.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if expected_hash and digest != expected_hash:
            raise ValueError("Model download checksum mismatch")
        partial.replace(target)
        verified[name] = digest
        print(f"{name}: verified", flush=True)
(root / "download-check.json").write_text(json.dumps(
    {"model": MODEL_ID, "revision": REVISION, "sha256": verified}, indent=2) + "\n", encoding="utf-8")
print("Local BGE-M3 ready: " + str(root), flush=True)
