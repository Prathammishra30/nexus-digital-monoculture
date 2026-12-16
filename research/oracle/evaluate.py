"""Graph-level exhaustive benchmark. Every method re-simulates K proposals."""

import json
import math
import random
import statistics
import time
from collections import defaultdict

import torch

from ai_engine.oracle.features import candidates, encode, order
from ai_engine.oracle.registry import card, load, predict
from risk_engine import CounterfactualEngine

from .dataset import CONFIG, OUT, exact, records
from .train import digest

K = CONFIG["k"]
clock = time.perf_counter


def quality(y, chosen, truth):
    def dcg(ids):
        return sum(y[i] / math.log2(j + 2) for j, i in enumerate(ids))

    missed = len(set(truth) - set(chosen))
    return {
        "recall": 1 - missed / K,
        "missed": missed,
        "ndcg": dcg(chosen) / dcg(truth),
        "recovery": sum(y[i] for i in chosen) / sum(y[i] for i in truth),
        "best": max(y[i] for i in chosen),
        "regret": y[truth[0]] - max(y[i] for i in chosen),
    }


def measure(graph, method, model, seed, labels):
    start = clock()
    feature_ms = 0
    inference_ms = 0
    if method in ("random", "enumeration"):
        _, pairs = candidates(graph)
        rng = random.Random(seed)
        scores = [rng.random() if method == "random" else 0 for _ in pairs]
    else:
        f = encode(graph)
        pairs = f["pairs"]
        feature_ms = (clock() - start) * 1000
        tick = clock()
        scores = predict(model, f) if model is not None else f["scores"][method]
        inference_ms = (clock() - tick) * 1000
    chosen = order(pairs, scores)[:K]
    tick = clock()
    engine = CounterfactualEngine(graph)
    results = [exact(engine, pairs[i]) for i in chosen]
    stop = clock()
    for i, r in zip(chosen, results, strict=True):
        assert dict(r, pair=list(r["pair"])) == labels[i]
    y = [r["impact"] for r in labels]
    truth = order(pairs, y)[:K]
    if y[truth[0]] == 0:
        raise ValueError("undefined zero-gain graph")
    return (
        dict(
            **quality(y, chosen, truth),
            feature_ms=feature_ms,
            inference_ms=inference_ms,
            verify_ms=(stop - tick) * 1000,
            total_ms=(stop - start) * 1000,
        ),
        chosen,
        truth,
    )


def stats(rows):
    return {
        k: {
            "mean": statistics.mean(r[k] for r in rows),
            "sd": statistics.pstdev(r[k] for r in rows),
        }
        for k in rows[0]
    }


def main():
    torch.set_num_threads(2)
    info = card()
    assert digest(OUT / "manifest.json") == info["manifest_sha256"]
    methods = dict.fromkeys(["random", "enumeration", "reach", "union", "pruning"])
    methods.update({r["name"]: load(r["name"]) for r in info["runs"]})
    report = {
        "classification": "SYNTHETIC",
        "k": K,
        "manifest": info["manifest_sha256"],
        "splits": {},
    }
    eligible = True
    for split in ("test", "regional", "incomplete"):
        grouped = defaultdict(list)
        details = []
        for row, g, labels in records(split):
            samples = defaultdict(list)
            chosen = {}
            for method, model in methods.items():
                metrics, indices, truth = measure(g, method, model, row["seed"], labels)
                chosen[method] = indices
                samples[method.split("-")[0]].append(metrics)
            for method, values in samples.items():
                grouped[method].append(
                    {k: statistics.mean(x[k] for x in values) for k in values[0]}
                )
            details.append(
                {
                    "seed": row["seed"],
                    "truth": truth,
                    "selected": chosen,
                    "impact": [r["impact"] for r in labels],
                    "unknown": [r["indeterminate"] for r in labels],
                }
            )
        summary = {m: stats(rows) for m, rows in grouped.items()}
        strongest = max(
            (m for m in summary if m != "gfsrt"),
            key=lambda m: summary[m]["recall"]["mean"],
        )
        deterministic = max(
            (m for m in summary if m not in ("gfsrt", "mlp", "random")),
            key=lambda m: summary[m]["recall"]["mean"],
        )
        passed = (
            summary["gfsrt"]["recall"]["mean"]
            >= summary[strongest]["recall"]["mean"] + 0.05
            and summary["gfsrt"]["total_ms"]["mean"]
            <= 1.25 * summary[deterministic]["total_ms"]["mean"]
        )
        if split != "incomplete":
            eligible &= passed
        report["splits"][split] = {
            "graphs": len(details),
            "summary": summary,
            "details": details,
            "strongest": strongest,
            "passed": passed,
        }
        print(
            split,
            [
                (m, round(v["recall"]["mean"], 3), round(v["total_ms"]["mean"], 2))
                for m, v in summary.items()
            ],
        )
    report["eligible"] = eligible
    (OUT / "benchmark.json").write_text(json.dumps(report, indent=2))
    print("eligible", eligible)


if __name__ == "__main__":
    main()
