from pathlib import Path
import numpy as np
from skimage import measure

ROOT = Path("data/bbbc039")

def find(folder, *patterns):
    out = []
    for pat in patterns:
        out += [p for p in (ROOT / folder).rglob(pat)
                if "__MACOSX" not in p.parts and not p.name.startswith("._")]
    return sorted(out)

def decode(mask):
    """Renk kodlu maskeyi, her çekirdeği ayrı tamsayı olan etiket matrisine çevirir."""
    if mask.ndim == 2:
        mask = mask[..., None]
    mask = mask[..., :3] if mask.shape[-1] > 3 else mask
    flat = mask.reshape(-1, mask.shape[-1])
    colors, counts = np.unique(flat, axis=0, return_counts=True)
    bg = colors[counts.argmax()]
    lab = np.zeros(mask.shape[:2], np.int32)
    n = 0
    for c in colors:
        if (c == bg).all():
            continue
        cc = measure.label((mask == c).all(axis=-1), connectivity=1)
        lab[cc > 0] = cc[cc > 0] + n
        n += cc.max()
    return lab