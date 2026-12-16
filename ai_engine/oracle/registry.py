"""Repository-owned local artifacts. No user-controlled paths."""

import hashlib
import json
import re
from pathlib import Path

from .features import SCHEMA

ROOT = Path(__file__).resolve().parents[2] / "research" / "oracle" / "results"


def card():
    return json.loads((ROOT / "registry.json").read_bytes())


def benchmark():
    return json.loads((ROOT / "benchmark.json").read_bytes())


def load(name=None):
    info = card()
    name = name or info["selected"]
    if (
        info["schema"] != SCHEMA
        or info["version"] != "1.0"
        or not re.fullmatch(r"(gfsrt|mlp)-[0-9]+", name)
    ):
        raise ValueError("incompatible artifact")
    run = next(r for r in info["runs"] if r["name"] == name)
    path = ROOT / (name + ".safetensors")
    if path.is_symlink() or path.stat().st_size > 512000:
        raise ValueError("unsupported artifact")
    blob = path.read_bytes()
    if "sha256:" + hashlib.sha256(blob).hexdigest() != run["sha256"]:
        raise ValueError("checksum mismatch")
    import torch
    from safetensors import SafetensorError
    from safetensors.torch import load as decode

    from .model import Ranker

    model = Ranker(run["attention"])
    try:
        model.load_state_dict(decode(blob), strict=True)
    except SafetensorError as exc:
        raise ValueError("invalid artifact") from exc
    if not all(torch.isfinite(p).all() for p in model.parameters()):
        raise ValueError("invalid weights")
    return model.eval()


def predict(model, f):
    import torch

    from .model import pack

    with torch.inference_mode():
        y = model(*pack([f]))[0]
        if not torch.isfinite(y).all():
            raise ValueError("invalid scores")
        return y.tolist()
