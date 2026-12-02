"""BBBC039 maskelerindeki küçük iç nesnelerin (alan < 30) kaynağını araştırır.

Proje kökünden çalıştırın:  python -m explore.check_small_objects
Çıktı: konsola sayılar, results/small_objects/ altına yakın çekimler.
data_utils.decode DEĞİŞTİRİLMEZ; burada connectivity parametreli bir kopyası var
ve connectivity=1 hâlinin orijinalle birebir aynı sonucu verdiği her görüntüde kontrol edilir.
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import ndimage as ndi
from skimage import io, measure, segmentation
from hucre_sayimi.evaluation.reference import decode
from experiments.paths import RESULTS_DIR, find

SMALL = 30
N_SAMPLES = 20
SEED = 0
HALF = 20                       # 40x40 yakın çekim
OUT = RESULTS_DIR / "small_objects"


def decode_conn(mask, connectivity):
    """data_utils.decode ile aynı mantık, sadece connectivity parametreli.
    Ayrıca her etiketin hangi renkten geldiğini döndürür."""
    if mask.ndim == 2:
        mask = mask[..., None]
    mask = mask[..., :3] if mask.shape[-1] > 3 else mask
    flat = mask.reshape(-1, mask.shape[-1])
    colors, counts = np.unique(flat, axis=0, return_counts=True)
    bg = colors[counts.argmax()]
    lab = np.zeros(mask.shape[:2], np.int32)
    color_of = {}
    n = 0
    for ci, c in enumerate(colors):
        if (c == bg).all():
            continue
        cc = measure.label((mask == c).all(axis=-1), connectivity=connectivity)
        lab[cc > 0] = cc[cc > 0] + n
        for k in range(1, cc.max() + 1):
            color_of[n + k] = ci
        n += cc.max()
    return lab, color_of


CROSS = ndi.generate_binary_structure(2, 1)   # 4-komşuluk
SQUARE = ndi.generate_binary_structure(2, 2)  # 8-komşuluk

imgs = find("images", "*.tif", "*.tiff")
masks = {p.stem: p for p in find("masks", "*.png")}

tot1 = tot2 = 0
diffs = []                      # (görüntü adı, n1, n2)
small = []                      # küçük iç nesne kayıtları
for ip in imgs:
    m = io.imread(masks[ip.stem])
    lab1, color_of = decode_conn(m, 1)
    lab2, _ = decode_conn(m, 2)
    assert np.array_equal(lab1, decode(m)), f"kopya decode farklı: {ip.name}"
    n1, n2 = len(color_of), len(np.unique(lab2)) - 1
    tot1 += n1; tot2 += n2
    diffs.append((ip.name, n1, n2))

    H, W = lab1.shape
    im = io.imread(ip).astype(float)
    lo, hi = np.percentile(im, [1, 99.5])
    big_means = [r.intensity_mean for r in measure.regionprops(lab1, im) if r.area >= SMALL]
    big_med = np.median(big_means) if big_means else np.nan

    for r in measure.regionprops(lab1, im):
        r0, c0, r1, c1 = r.bbox
        if r.area >= SMALL or r0 == 0 or c0 == 0 or r1 == H or c1 == W:
            continue
        obj = lab1 == r.label
        ring4 = ndi.binary_dilation(obj, CROSS) & ~obj
        ring8 = ndi.binary_dilation(obj, SQUARE) & ~obj
        nb4 = set(np.unique(lab1[ring4])) - {0}
        nb8 = set(np.unique(lab1[ring8])) - {0}
        same8 = {k for k in nb8 if color_of[k] == color_of[r.label]}
        small.append(dict(
            img=ip, label=r.label, area=int(r.area), centroid=r.centroid,
            touch4=bool(nb4), touch8=bool(nb8), same_color_diag=bool(same8),
            # conn=2'de bu nesne başka bir nesneyle birleşiyor mu?
            merges_conn2=len(np.unique(lab2[obj])) == 1 and
                         (lab2 == lab2[obj][0]).sum() > r.area,
            rel_bg=(r.intensity_mean - lo) / (hi - lo),
            rel_big=r.intensity_mean / big_med,
        ))

# ---------------- 1. connectivity karşılaştırması ----------------
d = np.array([n1 - n2 for _, n1, n2 in diffs])
print("1) decode connectivity karşılaştırması")
print(f"   (connectivity=1 kopyası, data_utils.decode ile 200/200 görüntüde birebir aynı)")
print(f"   toplam nesne  conn=1: {tot1}   conn=2: {tot2}   fark: {tot1 - tot2}")
print(f"   farkı olan görüntü: {(d > 0).sum()} / {len(d)}   "
      f"görüntü başına fark: max {d.max()}, ortalama {d.mean():.2f}")
for name, n1, n2 in sorted(diffs, key=lambda t: t[2] - t[1])[:5]:
    if n1 != n2:
        print(f"     {name[:40]:40s} conn1={n1} conn2={n2}")

# ---------------- 3. temas analizi ----------------
S = len(small)
cnt = lambda k: sum(s[k] for s in small)
areas = np.array([s["area"] for s in small])
print(f"\n3) Küçük iç nesneler (alan < {SMALL}): {S}")
print(f"   başka etiketle 4-komşu temas : {cnt('touch4')} ({100*cnt('touch4')/S:.1f}%)")
print(f"   başka etiketle 8-komşu temas : {cnt('touch8')} ({100*cnt('touch8')/S:.1f}%)")
print(f"   aynı renkli komşuya sadece çapraz temas (conn=2'de birleşir): "
      f"{cnt('same_color_diag')}  | conn=2'de gerçekten birleşen: {cnt('merges_conn2')}")
print(f"   hiçbir etiketle temas yok (izole): {S - cnt('touch8')}")
bins = [1, 5, 10, 15, 20, 25, 30]
h, _ = np.histogram(areas, bins)
print("   alan dağılımı:", ", ".join(f"[{a},{b}): {n}" for a, b, n in zip(bins, bins[1:], h)))
for grp, sel in (("temaslı", [s["touch8"] for s in small]),
                 ("izole", [not s["touch8"] for s in small])):
    sub = [s for s, k in zip(small, sel) if k]
    if sub:
        print(f"   {grp:8s}: n={len(sub):4d}  medyan alan {np.median([s['area'] for s in sub]):.0f}  "
              f"parlaklık/büyük çekirdek medyanı {np.median([s['rel_big'] for s in sub]):.2f}  "
              f"normalize parlaklık (p1→0, p99.5→1) {np.median([s['rel_bg'] for s in sub]):.2f}")

# ---------------- 2. yakın çekimler ----------------
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.png"):
    f.unlink()
rng = np.random.default_rng(SEED)
pick = rng.choice(S, size=min(N_SAMPLES, S), replace=False)
print(f"\n2) Yakın çekimler ({len(pick)} adet, seed={SEED}) -> {OUT}/")
cache = {}
for i, j in enumerate(sorted(pick)):
    s = small[j]
    if s["img"] not in cache:
        cache = {s["img"]: (io.imread(s["img"]).astype(float),
                            decode_conn(io.imread(masks[s["img"].stem]), 1)[0])}
    im, lab = cache[s["img"]]
    lo, hi = np.percentile(im, [1, 99.5])
    cy, cx = map(int, map(round, s["centroid"]))
    ys = slice(max(cy - HALF, 0), cy + HALF)
    xs = slice(max(cx - HALF, 0), cx + HALF)
    ci = np.clip((im[ys, xs] - lo) / (hi - lo), 0, 1)
    cl = lab[ys, xs]
    target = cl == s["label"]

    rgb = np.zeros(cl.shape + (3,))
    rgb[cl > 0] = 0.45                              # diğer nesneler gri
    rgb[target] = (1, 0.1, 0.1)                     # incelenen nesne kırmızı
    edges = segmentation.find_boundaries(cl, mode="inner") & ~target
    rgb[edges] = 0.85                               # komşu sınırları açık gri

    fig, ax = plt.subplots(1, 3, figsize=(9, 3.3))
    ax[0].imshow(ci, cmap="gray", interpolation="nearest"); ax[0].set_title("görüntü (gerilmiş)")
    ax[1].imshow(rgb, interpolation="nearest"); ax[1].set_title("maske (kırmızı = nesne)")
    ax[2].imshow(ci, cmap="gray", interpolation="nearest")
    ax[2].contour(target, levels=[0.5], colors="r", linewidths=1)
    ax[2].set_title("üst üste")
    for a in ax:
        a.set_xticks([]); a.set_yticks([])
    tag = "temasli" if s["touch8"] else "izole"
    fig.suptitle(f"{s['img'].stem[:24]}  lbl {s['label']}  alan {s['area']}  {tag}  "
                 f"parlaklık/büyük {s['rel_big']:.2f}", fontsize=9)
    fig.tight_layout()
    fname = OUT / f"{i:02d}_{tag}_a{s['area']}.png"
    fig.savefig(fname, dpi=110); plt.close(fig)
    print(f"   {fname.name:28s} {s['img'].stem[:24]} ({cy},{cx})")
