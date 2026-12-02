from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = PROJECT_ROOT / "data" / "bbbc039"
RESULTS_DIR = PROJECT_ROOT / "results"
SPLIT_FILE = Path(__file__).with_name("split.json")


def find(folder, *patterns):
    out = []
    for pat in patterns:
        out += [p for p in (DATASET_ROOT / folder).rglob(pat)
                if "__MACOSX" not in p.parts and not p.name.startswith("._")]
    return sorted(out)
