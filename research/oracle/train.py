"""Fixed-budget synthetic regression training. No held-out partitions used."""

import argparse
import copy
import hashlib
import json
import platform
import time
from datetime import datetime, timezone

import torch
from safetensors.torch import save_file

from ai_engine.oracle.features import SCHEMA, encode
from ai_engine.oracle.model import Ranker, pack

from .dataset import CONFIG, OUT, SIMULATOR, records


def digest(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(split, device):
    samples = []
    targets = []
    for _, graph, labels in records(split):
        f = encode(graph)
        assert f["pairs"] == [tuple(r["pair"]) for r in labels]
        samples.append(f)
        targets.append(torch.tensor([r["impact"] / f["total"] for r in labels]))
    y = torch.nn.utils.rnn.pad_sequence(targets, batch_first=True, padding_value=-1)
    return pack(samples, device), y.to(device)


def loss(pred, y):
    valid = y >= 0
    return (((pred - y).square() * valid).sum(1) / valid.sum(1)).mean()


def train(seed, attention, training, validation, device):
    torch.manual_seed(seed)
    start = time.perf_counter()
    model = Ranker(attention).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=CONFIG["lr"])
    inputs, y = training
    history = []
    best = float("inf")
    for epoch in range(min(CONFIG["epochs"], 100)):
        model.train()
        losses = []
        for indices in torch.randperm(len(y), device=device).split(CONFIG["batch"]):
            optimizer.zero_grad()
            output = model(*(v[indices] for v in inputs))
            value = loss(output, y[indices])
            value.backward()
            optimizer.step()
            losses.append(value.item())
        model.eval()
        with torch.inference_mode():
            score = loss(model(*validation[0]), validation[1]).item()
        history.append(
            {
                "epoch": epoch + 1,
                "train": sum(losses) / len(losses),
                "validation": score,
            }
        )
        if score < best:
            best, selected, state = score, epoch, copy.deepcopy(model.state_dict())
        if epoch - selected >= CONFIG["patience"]:
            break
    name = ("gfsrt" if attention else "mlp") + f"-{seed}"
    file = OUT / (name + ".safetensors")
    save_file({k: v.cpu().contiguous() for k, v in state.items()}, str(file))
    return {
        "name": name,
        "seed": seed,
        "attention": attention,
        "parameters": sum(p.numel() for p in model.parameters()),
        "best_epoch": selected + 1,
        "best_validation": best,
        "history": history,
        "sha256": digest(file),
        "bytes": file.stat().st_size,
        "seconds": time.perf_counter() - start,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    device = parser.parse_args().device
    torch.set_num_threads(2)
    start = time.perf_counter()
    training, validation = (prepare(s, device) for s in ("train", "validation"))
    runs = []
    for attention in (False, True):
        for seed in CONFIG["seeds"]:
            result = train(seed, attention, training, validation, device)
            print(
                result["name"], result["best_validation"], result["seconds"], flush=True
            )
            runs.append(result)
    selected = min(
        (m for m in runs if m["attention"]), key=lambda m: m["best_validation"]
    )
    card = {
        "model": "NEXUS GFSRT",
        "version": "1.0",
        "architecture": "feature transformer 2x32, 4 heads, FF64, dropout 0.1, symmetric pair head",
        "schema": SCHEMA,
        "config": CONFIG,
        "simulator": SIMULATOR,
        "classification": "SYNTHETIC",
        "manifest_sha256": digest(OUT / "manifest.json"),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "seconds": time.perf_counter() - start,
        "torch": torch.__version__,
        "device": device,
        "hardware": platform.processor(),
        "selected": selected["name"],
        "runs": runs,
        "eligible": False,
        "status": "EXPERIMENTAL",
        "limits": {"max_candidates": 24, "max_nodes": 400, "max_edges": 600},
        "limitations": "Synthetic simulator supervision only. No failure probability or operational assurance.",
    }
    (OUT / "registry.json").write_text(json.dumps(card, indent=2))
    print("total", card["seconds"])


if __name__ == "__main__":
    main()
