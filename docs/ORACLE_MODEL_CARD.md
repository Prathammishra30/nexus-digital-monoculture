# NEXUS GFSRT 1.0 · EXPERIMENTAL

**Deployment decision — no-go.** This model learns simulator-generated patterns in SYNTHETIC networks. It has no training on observed bank failures. Priorities are neither outage probabilities nor authoritative banking-risk assessments. Only the exact engine and verified evidence determine reported impacts.

## Implementation

Each candidate gets a learned four-type embedding plus an eight-feature linear projection to width 32. Two PyTorch TransformerEncoder layers use four heads, feed-forward width 64, GELU, 0.1 dropout and explicit key padding masks. Matrix parameters are independently Xavier-initialized. No positions or vendor names enter attention. A symmetric pair representation concatenates the sum, absolute difference and product of contextual vectors with five structural interactions. A 101→48→1 GELU head predicts normalized impact. There are 22,449 trainable parameters. The matched MLP removes attention, leaving 5,361.

This is a graph-aware feature transformer. It uses no Graphormer spatial attention bias or GraphGPS local message-passing stack. Structural encoding and graph attention motivations come from [Graphormer](https://proceedings.neurips.cc/paper/2021/hash/f1c1592588411002af340cbaedd6fc33-Abstract.html) and [GraphGPS](https://proceedings.neurips.cc/paper_files/paper/2022/hash/5d4834a159f1547b267a05a4e2b7cf5e-Abstract-Conference.html). See also [TransformerEncoder](https://docs.pytorch.org/docs/stable/generated/torch.nn.modules.transformer.TransformerEncoder.html), [reproducibility](https://docs.pytorch.org/docs/stable/notes/randomness.html) and [serialization](https://docs.pytorch.org/docs/stable/notes/serialization). There is no novelty claim.

## Training and artifacts

AdamW at 0.002, batch eight graphs, up to 40 epochs, patience seven, seeds 17, 41, 73. Each graph contributes mean squared error across its real pairs. The target is criticality-weighted impact divided by the graph's total service criticality. Padding contributes no loss. Best validation MSE selects each checkpoint. Seed 73 had the lowest transformer validation loss (0.013662, epoch 37). Its Safetensors file is 92,596 bytes. All six checkpoints, losses, checksums and timestamps are in [the registry](../research/oracle/results/registry.json). [Evaluation](ORACLE_EVALUATION.md) averages seeds instead of selecting by test performance.

## Reproduction

Use a separate Python 3.14.3 environment. From the repository root run

```sh
python -m pip install -r requirements-oracle.lock
python -m research.oracle.dataset
python -m research.oracle.replay
python -m research.oracle.demo
```

Replay trains to temporary storage and checks exact histories, checkpoint digests and evaluation selections against the recorded experiment. For a new experiment run `python -m research.oracle.train --device cpu` after generation, then `python -m research.oracle.evaluate`. These commands replace research artifacts. Use an isolated checkout for new results. Edit [small.json](../research/oracle/small.json) before a fresh experiment. CPU training uses two threads. CUDA is an optional training argument with a compatible installation, untested here. Different hardware and dependency versions can change numerical results. No GPU driver changes or model downloads are required.
