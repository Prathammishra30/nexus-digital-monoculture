"""Opt-in research checks, skipped on lightweight installations."""

import pytest

from ai_engine.oracle import registry
from ai_engine.oracle.features import encode
from research.oracle.dataset import generate

torch = pytest.importorskip("torch")
pytest.importorskip("safetensors")


def test_mask_symmetry_permutation():
    from ai_engine.oracle.model import pack

    model = registry.load()
    samples = sorted(
        [encode(generate(i, "hub")) for i in range(6)], key=lambda f: len(f["x"])
    )
    short, long = samples[0], samples[-1]
    with torch.inference_mode():
        x, mask, pairs, z = pack([short, long])
        assert mask[0].any()
        y = model(x, mask, pairs, z)
        assert torch.allclose(y, model(x, mask, pairs.flip(-1), z), atol=1e-5)
        assert torch.allclose(
            y[0, : len(short["pairs"])], model(*pack([short]))[0], atol=1e-5
        )
        assert torch.allclose(
            y, model(x.flip(1), mask.flip(1), x.shape[1] - 1 - pairs, z), atol=1e-5
        )
        x[mask] = 0
        assert torch.isfinite(model(x, mask, pairs, z)).all()
    short["x"][0][2] = float("nan")
    with pytest.raises(ValueError):
        pack([short])


def test_gradient():
    from ai_engine.oracle.model import Ranker, pack

    m = Ranker()
    m(*pack([encode(generate(100, "redundant"))])).sum().backward()
    assert m.encoder.layers[0].self_attn.in_proj_weight.grad.abs().sum() > 0


def test_checkpoint():
    model = registry.load()
    assert not model.training
    assert sum(p.numel() for p in model.parameters()) == 22449
    assert len(registry.predict(model, encode(generate(17, "hub")))) > 0


def test_features_ignore_scores():
    from ai_engine.oracle.model import pack

    f = encode(generate(10, "distributed"))
    original = pack([f])
    f["scores"] = {"pruning": [-1] * len(f["pairs"])}
    f["ids"] = ["redacted"] * len(f["ids"])
    assert all(torch.equal(a, b) for a, b in zip(original, pack([f]), strict=True))
