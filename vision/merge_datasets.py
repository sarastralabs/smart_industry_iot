"""
Download + merge two Roboflow YOLOv8 datasets into vision/dataset/.

Skips the Roboflow browser Upload/Generate merge. Instead:
  1. Downloads Construction Site Safety (PPE) and Fall Detection via API
  2. Remaps class IDs so both datasets share one unified names list
  3. Writes a combined data.yaml + train/valid/test folders

Usage (from vision/):
  pip install roboflow pyyaml
  set ROBOFLOW_API_KEY=your_key_here     # PowerShell: $env:ROBOFLOW_API_KEY="..."
  python merge_datasets.py

Get a free API key: https://app.roboflow.com → Settings → Roboflow API
"""

from __future__ import annotations

import os
import shutil
import yaml
from pathlib import Path

# ---------------- Config ----------------
WORKSPACE = "roboflow-universe-projects"
PPE_PROJECT = "construction-site-safety"
PPE_VERSION = 30
FALL_PROJECT = "fall-detection-ca3o8"
FALL_VERSION = 4

# Where raw downloads land (temporary)
DOWNLOADS_DIR = Path("downloads")
# Final merged output — matches train_yolo.py DATA_YAML_PATH
OUTPUT_DIR = Path("dataset")

# Prefer versions with less Roboflow-side augmentation when possible.
# Fall v4 is heavily augmented (3x); YOLO will augment again during training.
# If you later find a lighter version, change FALL_VERSION above.
# -----------------------------------------


def require_api_key() -> str:
    key = os.environ.get("ROBOFLOW_API_KEY", "").strip()
    if not key:
        raise SystemExit(
            "ROBOFLOW_API_KEY is not set.\n"
            "  1. Go to https://app.roboflow.com → Settings → Roboflow API\n"
            "  2. Copy your Private API Key\n"
            "  3. PowerShell:  $env:ROBOFLOW_API_KEY=\"YOUR_KEY\"\n"
            "  4. Re-run:     python merge_datasets.py"
        )
    return key


def download_dataset(api_key: str, project_id: str, version: int, dest_parent: Path) -> Path:
    """Download a Universe dataset in YOLOv8 format. Returns path to the folder with data.yaml."""
    from roboflow import Roboflow

    dest_parent.mkdir(parents=True, exist_ok=True)
    rf = Roboflow(api_key=api_key)
    project = rf.workspace(WORKSPACE).project(project_id)
    print(f"Downloading {WORKSPACE}/{project_id} v{version} → YOLOv8 ...")
    # location= forces download into our downloads/ tree instead of CWD
    ds = project.version(version).download("yolov8", location=str(dest_parent / project_id))
    root = Path(ds.location)
    yaml_path = root / "data.yaml"
    if not yaml_path.exists():
        # Some SDK versions nest one level deeper
        matches = list(root.rglob("data.yaml"))
        if not matches:
            raise FileNotFoundError(f"No data.yaml found under {root}")
        root = matches[0].parent
    print(f"  → {root}")
    return root


def load_names(data_yaml: Path) -> list[str]:
    with open(data_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    names = cfg.get("names", [])
    if isinstance(names, dict):
        names = [names[i] for i in sorted(names.keys())]
    return list(names)


def find_split_dirs(dataset_root: Path) -> dict[str, tuple[Path, Path]]:
    """
    Return {split: (images_dir, labels_dir)} for train/valid/test.
    Roboflow uses 'valid' or 'val' depending on export.
    """
    splits = {}
    for split in ("train", "valid", "val", "test"):
        img = dataset_root / split / "images"
        lbl = dataset_root / split / "labels"
        if img.is_dir() and lbl.is_dir():
            # normalize 'val' → 'valid' for our output
            key = "valid" if split == "val" else split
            splits[key] = (img, lbl)
    return splits


def remap_label_file(src: Path, dst: Path, id_map: dict[int, int]) -> None:
    """Rewrite YOLO .txt lines with remapped class ids. Skip empty/malformed lines."""
    lines_out = []
    with open(src, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            old_id = int(parts[0])
            if old_id not in id_map:
                continue
            parts[0] = str(id_map[old_id])
            lines_out.append(" ".join(parts))
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(lines_out) + ("\n" if lines_out else ""))


def copy_split(
    images_dir: Path,
    labels_dir: Path,
    out_images: Path,
    out_labels: Path,
    id_map: dict[int, int],
    prefix: str,
) -> int:
    """Copy images + remapped labels. Prefix filenames to avoid collisions across datasets."""
    out_images.mkdir(parents=True, exist_ok=True)
    out_labels.mkdir(parents=True, exist_ok=True)
    count = 0
    for img in images_dir.iterdir():
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            continue
        stem = img.stem
        label_src = labels_dir / f"{stem}.txt"
        new_stem = f"{prefix}_{stem}"
        shutil.copy2(img, out_images / f"{new_stem}{img.suffix}")
        if label_src.exists():
            remap_label_file(label_src, out_labels / f"{new_stem}.txt", id_map)
        else:
            # image with no objects — still valid for YOLO (empty label file)
            (out_labels / f"{new_stem}.txt").write_text("", encoding="utf-8")
        count += 1
    return count


def merge(ppe_root: Path, fall_root: Path, output: Path) -> list[str]:
    ppe_names = load_names(ppe_root / "data.yaml")
    fall_names = load_names(fall_root / "data.yaml")

    # Unified class list: PPE classes first, then any fall classes not already present
    combined: list[str] = list(ppe_names)
    for name in fall_names:
        if name not in combined:
            combined.append(name)

    ppe_id_map = {i: i for i in range(len(ppe_names))}
    fall_id_map = {i: combined.index(name) for i, name in enumerate(fall_names)}

    print("\nPPE classes: ", ppe_names)
    print("Fall classes:", fall_names)
    print("Combined:    ", combined)
    print("Fall ID remap:", fall_id_map)

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    ppe_splits = find_split_dirs(ppe_root)
    fall_splits = find_split_dirs(fall_root)
    all_splits = sorted(set(ppe_splits) | set(fall_splits))

    for split in all_splits:
        out_img = output / split / "images"
        out_lbl = output / split / "labels"
        n = 0
        if split in ppe_splits:
            img_d, lbl_d = ppe_splits[split]
            n += copy_split(img_d, lbl_d, out_img, out_lbl, ppe_id_map, prefix="ppe")
        if split in fall_splits:
            img_d, lbl_d = fall_splits[split]
            n += copy_split(img_d, lbl_d, out_img, out_lbl, fall_id_map, prefix="fall")
        print(f"[{split}] copied {n} images")

    data_yaml = {
        "path": str(output.resolve()),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "nc": len(combined),
        "names": combined,
    }
    # Only keep splits that exist
    if not (output / "valid" / "images").is_dir() and (output / "val" / "images").is_dir():
        data_yaml["val"] = "val/images"
    if not (output / "test" / "images").is_dir():
        data_yaml.pop("test", None)

    with open(output / "data.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(data_yaml, f, sort_keys=False, default_flow_style=False)

    print(f"\nWrote {output / 'data.yaml'}")
    return combined


def main():
    api_key = require_api_key()
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

    ppe_root = download_dataset(api_key, PPE_PROJECT, PPE_VERSION, DOWNLOADS_DIR)
    fall_root = download_dataset(api_key, FALL_PROJECT, FALL_VERSION, DOWNLOADS_DIR)

    combined = merge(ppe_root, fall_root, OUTPUT_DIR)

    print("\n" + "=" * 50)
    print(f"DONE. Merged classes ({len(combined)}): {combined}")
    print("=" * 50)
    print("Next:")
    print("  python inspect_dataset.py --data_yaml dataset/data.yaml")
    print("Then paste the Classes (...) line back into chat for a sanity check.")


if __name__ == "__main__":
    main()
