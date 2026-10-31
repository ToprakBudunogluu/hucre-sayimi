from pathlib import Path
import numpy as np
from skimage import io, measure, exposure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path("data/bbbc039")

def find(folder, *patterns):
    out = []
    for pat in patterns:
        out += [p for p in (ROOT / folder).rglob(pat)
                if "__MACOSX" not in p.parts and not p.name.startswith("._")]
    return sorted(out)

def decode(mask):
    """Renk/değer kodlu maskeyi, her çekirdeği ayrı tamsayı olan etiket matrisine çevirir."""
    if mask.ndim == 2:
        mask = mask[..., None]
    mask = mask[..., :3] if mask.shape[-1] > 3 else mask
    flat = mask.reshape(-1, mask.shape[-1])
    colors, counts = np.unique(flat, axis=0, return_counts=True)
    bg = colors[counts.argmax()]                      # en sık görülen renk = arka plan
    lab = np.zeros(mask.shape[:2], np.int32)
    n = 0
    for c in colors:
        if (c == bg).all():
            continue
        cc = measure.label((mask == c).all(axis=-1), connectivity=1)
        lab[cc > 0] = cc[cc > 0] + n
        n += cc.max()
    return lab, len(colors), bg

imgs = find("images", "*.tif", "*.tiff")
masks = find("masks", "*.png")
print(f"{len(imgs)} görüntü, {len(masks)} maske")
print("örnek görüntü adları:", [p.name for p in imgs[:3]])
print("örnek maske adları  :", [p.name for p in masks[:3]])
print("eşleşmeyen stem sayısı:", len({p.stem for p in imgs} ^ {p.stem for p in masks}))

# --- ilk görüntü
im = io.imread(imgs[0])
print(f"\nGörüntü: dtype={im.dtype}, shape={im.shape}, min={im.min()}, max={im.max()}, "
      f"p1={np.percentile(im,1):.0f}, p99={np.percentile(im,99):.0f}")

m = io.imread(masks[0])
lab0, ncol, bg = decode(m)
print(f"Maske: dtype={m.dtype}, shape={m.shape}, benzersiz renk/değer={ncol}, arka plan={bg}, "
      f"nesne sayısı={lab0.max()}")

# --- tüm maskeler: sayılar ve kenar kontrolü
per_img, areas, border, total = [], [], 0, 0
for p in masks:
    lab, _, _ = decode(io.imread(p))
    H, W = lab.shape
    regs = measure.regionprops(lab)
    per_img.append(len(regs))
    for r in regs:
        areas.append(r.area)
        total += 1
        r0, c0, r1, c1 = r.bbox
        if r0 == 0 or c0 == 0 or r1 == H or c1 == W:
            border += 1

areas = np.array(areas)
print(f"\nToplam nesne: {total}")
print(f"Görüntü başına nesne: min={min(per_img)}, medyan={int(np.median(per_img))}, max={max(per_img)}")
print(f"Kenara değen nesne: {border} (%{100*border/total:.1f})")
print(f"Alan (piksel): min={areas.min()}, medyan={int(np.median(areas))}, max={areas.max()}, "
      f"<30 piksel olan={int((areas<30).sum())}")

# --- önizleme
disp = exposure.rescale_intensity(im.astype(float), in_range=(np.percentile(im, 1), np.percentile(im, 99)), out_range=(0, 1))
fig, ax = plt.subplots(1, 3, figsize=(15, 5))
ax[0].imshow(im, cmap="gray"); ax[0].set_title("ham (otomatik aralık)")
ax[1].imshow(disp, cmap="gray"); ax[1].set_title("kontrast gerilmiş")
ax[2].imshow(lab0, cmap="nipy_spectral"); ax[2].set_title(f"maske ({lab0.max()} nesne)")
for a in ax: a.axis("off")
Path("results").mkdir(exist_ok=True)
plt.tight_layout(); plt.savefig("results/preview.png", dpi=100)
print("\nresults/preview.png kaydedildi")