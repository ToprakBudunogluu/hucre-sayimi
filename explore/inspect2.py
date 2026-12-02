import numpy as np
from skimage import io, measure
from hucre_sayimi.evaluation.reference import decode
from experiments.paths import find

imgs = find("images", "*.tif", "*.tiff")
masks = {p.stem: p for p in find("masks", "*.png")}

areas, on_border = [], []
p1s, p99s, empty = [], [], []
for ip in imgs:
    im = io.imread(ip)
    p1s.append(np.percentile(im, 1)); p99s.append(np.percentile(im, 99))
    lab = decode(io.imread(masks[ip.stem]))
    H, W = lab.shape
    regs = measure.regionprops(lab)
    if not regs:
        empty.append((ip.name, round(float(p99s[-1]))))
    for r in regs:
        r0, c0, r1, c1 = r.bbox
        areas.append(r.area)
        on_border.append(r0 == 0 or c0 == 0 or r1 == H or c1 == W)

areas, on_border = np.array(areas), np.array(on_border)
qs = [1, 5, 25, 50, 75, 95, 99]

print("Boş maskeli görüntüler (ad, p99):", empty)
print("\nAlan yüzdelikleri (1,5,25,50,75,95,99):")
print("  iç nesneler    :", np.percentile(areas[~on_border], qs).round().astype(int))
print("  kenar nesneleri:", np.percentile(areas[on_border], qs).round().astype(int))

for t in (5, 30):
    small = areas < t
    print(f"\nAlan < {t}: toplam {small.sum()}, kenarda {(small & on_border).sum()}, içeride {(small & ~on_border).sum()}")

p1s, p99s = np.array(p1s), np.array(p99s)
print(f"\nGörüntü başına p1 : min {p1s.min():.0f}, medyan {np.median(p1s):.0f}, max {p1s.max():.0f}")
print(f"Görüntü başına p99: min {p99s.min():.0f}, medyan {np.median(p99s):.0f}, max {p99s.max():.0f}")