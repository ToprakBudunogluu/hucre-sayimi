"""CONTEXT.md §12.11'de yayımlanan test özeti, rapordaki yuvarlamayla."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReportedResult:
    name: str
    mae: float
    f1: tuple[float, float, float]


TEST_IMAGE_COUNT = 160
TEST_DATE = "30.11.2026"
IOU_THRESHOLDS = (0.5, 0.7, 0.9)
TEST_RESULTS = (
    ReportedResult("Son yapılandırma", 4.30, (0.925, 0.885, 0.651)),
    ReportedResult("Watershed kapalı", 19.93, (0.825, 0.757, 0.597)),
    ReportedResult("Gauss filtre", 4.46, (0.923, 0.879, 0.564)),
    ReportedResult("Otsu eşikleme", 8.80, (0.892, 0.844, 0.617)),
    ReportedResult("Başlangıç yöntemi", 26.63, (0.777, 0.701, 0.500)),
)

DENSITY_GROUPS = ("Seyrek (0–104)", "Orta (104–140)", "Yoğun (140–231)")
DENSITY_MAE = (3.7, 4.2, 5.0)
DENSITY_F1 = (0.923, 0.939, 0.916)
BRIGHTNESS_GROUPS = ("Sönük", "Orta", "Parlak")
BRIGHTNESS_F1 = (0.919, 0.924, 0.931)
