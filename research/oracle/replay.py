"""CPU reproducibility check in a scratch directory. Run after dataset generation."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import torch

from . import evaluate, train
from .dataset import OUT


def main():
    torch.set_num_threads(2)
    inputs = train.prepare("train", "cpu"), train.prepare("validation", "cpu")
    registry = json.loads((OUT / "registry.json").read_bytes())
    with TemporaryDirectory() as path, patch.object(train, "OUT", Path(path)):
        for run in registry["runs"]:
            other = train.train(run["seed"], run["attention"], *inputs, "cpu")
            if other["sha256"] != run["sha256"] or other["history"] != run["history"]:
                raise ValueError("Training replay differs for " + run["name"])
            print(run["name"], "matched")
        scratch = Path(path)
        (scratch / "manifest.json").write_bytes((OUT / "manifest.json").read_bytes())
        with patch.object(evaluate, "OUT", scratch):
            evaluate.main()
        expected = json.loads((OUT / "benchmark.json").read_bytes())
        actual = json.loads((scratch / "benchmark.json").read_bytes())
        for split, row in expected["splits"].items():
            if row["details"] != actual["splits"][split]["details"]:
                raise ValueError("Held-out replay differs for " + split)
        print("All held-out pair selections matched")


if __name__ == "__main__":
    main()
