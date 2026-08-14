"""
Evidence-based retrain prep (after diagnosis of ppe_fall_run1-3).

Problems found:
  - Fall-Detected dominates train (~9441) vs PPE classes (hundreds) → model bias
  - ~15 rare vehicle classes with tiny counts drag overall mAP50
  - Vest ↔ NO-Vest and Hardhat ↔ NO-Hardhat confuse; many FN→background
  - Merge remapping was NOT buggy (Fall only has Fall-Detected)

This script builds dataset_core/ from the existing merged dataset/:
  1. Keep only safety-relevant classes (remap IDs)
  2. Cap Fall-Detected images per split (undersample) to reduce imbalance
  3. Write a new data.yaml for a cleaner retrain

Usage (from vision/):
  python prepare_core_dataset.py
  # then point train_yolo.py DATA_YAML_PATH at dataset_core/data.yaml and retrain
"""

from __future__ import annotations

import random
import shutil
from collections import defaultdict
from pathlib import Path

import yaml

SRC = Path("dataset")
DST = Path("dataset_core")
FALL_IMAGE_CAP = {
    "train": 1200,  # ~same order as Person/PPE volume after filter
    "valid": 300,
    "test": 200,
}
SEED = 42

# Keep these exact names from the merged data.yaml (order = new class ids)
CORE_CLASSES = [
    "Hardhat",
    "NO-Hardhat",
    "Safety Vest",
    "NO-Safety Vest",
    "Mask",
    "NO-Mask",
    "Gloves",
    "Person",
    "machinery",
    "Fall-Detected",
]


def load_names(data_yaml: Path) -> list[str]:
    with open(data_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    names = cfg["names"]
    if isinstance(names, dict):
        names = [names[i] for i in sorted(names.keys())]
    return list(names)


def label_has_kept_class(label_path: Path, keep_old_ids: set[int]) -> bool:
    if not label_path.exists():
        return False
    for line in label_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        cid = int(line.split()[0])
        if cid in keep_old_ids:
            return True
    return False


def remap_label(src: Path, dst: Path, id_map: dict[int, int]) -> None:
    out = []
    for line in src.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        old = int(parts[0])
        if old not in id_map:
            continue
        parts[0] = str(id_map[old])
        out.append(" ".join(parts))
    dst.write_text(("\n".join(out) + ("\n" if out else "")), encoding="utf-8")


def process_split(split: str, old_names: list[str], id_map: dict[int, int]) -> int:
    src_img = SRC / split / "images"
    src_lbl = SRC / split / "labels"
    dst_img = DST / split / "images"
    dst_lbl = DST / split / "labels"
    if not src_img.is_dir():
        return 0
    dst_img.mkdir(parents=True, exist_ok=True)
    dst_lbl.mkdir(parents=True, exist_ok=True)

    keep_old_ids = set(id_map.keys())
    fall_old_id = old_names.index("Fall-Detected")

    fall_imgs = []
    other_imgs = []
    for img in src_img.iterdir():
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            continue
        lbl = src_lbl / f"{img.stem}.txt"
        if not label_has_kept_class(lbl, keep_old_ids):
            continue
        # Treat as fall-image if any Fall-Detected box present
        is_fall = False
        if lbl.exists():
            for line in lbl.read_text(encoding="utf-8").splitlines():
                if line.strip() and int(line.split()[0]) == fall_old_id:
                    is_fall = True
                    break
        (fall_imgs if is_fall else other_imgs).append(img)

    rng = random.Random(SEED)
    rng.shuffle(fall_imgs)
    cap = FALL_IMAGE_CAP.get(split, len(fall_imgs))
    fall_keep = fall_imgs[: min(cap, len(fall_imgs))]

    selected = other_imgs + fall_keep
    for img in selected:
        lbl = src_lbl / f"{img.stem}.txt"
        shutil.copy2(img, dst_img / img.name)
        if lbl.exists():
            remap_label(lbl, dst_lbl / f"{img.stem}.txt", id_map)
        else:
            (dst_lbl / f"{img.stem}.txt").write_text("", encoding="utf-8")

    print(
        f"[{split}] kept {len(selected)} images "
        f"(ppe/other={len(other_imgs)}, fall={len(fall_keep)}/{len(fall_imgs)})"
    )
    return len(selected)


def main():
    old_names = load_names(SRC / "data.yaml")
    missing = [c for c in CORE_CLASSES if c not in old_names]
    if missing:
        raise SystemExit(f"CORE_CLASSES missing from dataset: {missing}")

    id_map = {old_names.index(name): i for i, name in enumerate(CORE_CLASSES)}
    print("Old → new class remap:")
    for old_id, new_id in sorted(id_map.items(), key=lambda x: x[1]):
        print(f"  {old_id:2d} {old_names[old_id]:20s} → {new_id:2d} {CORE_CLASSES[new_id]}")

    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)

    total = 0
    for split in ("train", "valid", "test"):
        total += process_split(split, old_names, id_map)

    data_yaml = {
        "path": str(DST.resolve()),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "nc": len(CORE_CLASSES),
        "names": CORE_CLASSES,
    }
    with open(DST / "data.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(data_yaml, f, sort_keys=False)

    print(f"\nWrote {DST / 'data.yaml'} ({total} images total)")
    print("Next:")
    print("  python inspect_dataset.py --data_yaml dataset_core/data.yaml")
    print("  # then set DATA_YAML_PATH = 'dataset_core/data.yaml' in train_yolo.py and retrain")


if __name__ == "__main__":
    main()
