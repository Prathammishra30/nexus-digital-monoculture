"""Optional research runtime. App imports this only on a trusted neural request."""

from itertools import combinations

import torch
from torch import nn


def pack(samples, device="cpu"):
    counts = [len(f["x"]) for f in samples]
    width = max(counts)
    count = max(len(f["pairs"]) for f in samples)
    x = torch.zeros(len(samples), width, 9)
    z = torch.zeros(len(samples), count, 5)
    idx = torch.zeros(len(samples), count, 2, dtype=torch.long)
    for i, f in enumerate(samples):
        n = counts[i]
        m = len(f["pairs"])
        if n < 2 or m != n * (n - 1) // 2:
            raise ValueError("invalid pair universe")
        x[i, :n] = torch.tensor(f["x"])
        z[i, :m] = torch.tensor(f["z"])
        idx[i, :m] = torch.tensor(list(combinations(range(n), 2)))
    mask = torch.arange(width)[None, :] >= torch.tensor(counts)[:, None]
    if not torch.isfinite(x).all() or not torch.isfinite(z).all():
        raise ValueError("nonfinite input")
    return tuple(t.to(device) for t in (x, mask, idx, z))


class Ranker(nn.Module):
    def __init__(self, attention=True):
        super().__init__()
        self.types = nn.Embedding(4, 32)
        self.project = nn.Linear(8, 32)
        self.encoder = (
            nn.TransformerEncoder(
                nn.TransformerEncoderLayer(
                    32, 4, 64, 0.1, batch_first=True, activation="gelu"
                ),
                2,
                enable_nested_tensor=False,
            )
            if attention
            else nn.Identity()
        )
        self.head = nn.Sequential(nn.Linear(101, 48), nn.GELU(), nn.Linear(48, 1))
        for p in self.parameters():
            if p.dim() > 1:
                nn.init.xavier_uniform_(p)

    def forward(self, x, mask, idx, z):
        h = self.project(x[:, :, 1:]) + self.types(x[:, :, 0].long())
        if isinstance(self.encoder, nn.TransformerEncoder):
            h = self.encoder(h, src_key_padding_mask=mask)
        batch = torch.arange(x.size(0), device=x.device)[:, None]
        a, b = (h[batch, idx[:, :, j]] for j in (0, 1))
        return self.head(torch.cat([a + b, (a - b).abs(), a * b, z], -1)).squeeze(-1)
