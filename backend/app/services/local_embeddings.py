from functools import lru_cache
from pathlib import Path
from importlib.util import find_spec
from threading import Lock
import math

from ..config import settings
from ..errors import fail

_lock = Lock()


def available():
    root = Path(settings.embedding_model_path)
    return find_spec("sentence_transformers") is not None and any((root / name).is_file() for name in ("model.safetensors", "pytorch_model.bin")) and (root / "tokenizer_config.json").is_file()


def model_key():
    root = Path(settings.embedding_model_path)
    path = root / ("model.safetensors" if (root / "model.safetensors").is_file() else "pytorch_model.bin")
    return f"bge-m3-local:{path.stat().st_size}:{path.stat().st_mtime_ns}" if path.is_file() else "bge-m3-unavailable"


@lru_cache(maxsize=1)
def _model(path, revision):
    from sentence_transformers import SentenceTransformer
    import torch
    torch.set_num_threads(4)
    model = SentenceTransformer(path, device="cpu", local_files_only=True, trust_remote_code=False)
    model.max_seq_length = 512
    if model.get_sentence_embedding_dimension() != settings.embedding_dim:
        raise ValueError("Embedding dimension does not match the configured contract")
    return model


def encode(texts):
    if not available():
        fail(503, "AI_UNAVAILABLE", "本地 BGE-M3 尚未准备好，可以先用名称或属性搜索")
    try:
        with _lock:
            result = _model(str(Path(settings.embedding_model_path).resolve()), model_key()).encode(
                texts, batch_size=8, normalize_embeddings=True, show_progress_bar=False).tolist()
        if any(len(v) != settings.embedding_dim or any(not math.isfinite(n) for n in v) for v in result):
            raise ValueError("Invalid local embeddings")
        return result
    except (ImportError, OSError, RuntimeError, ValueError):
        fail(503, "AI_UNAVAILABLE", "本地语义模型加载失败，可以先用名称或属性搜索")
