"""
Dataset inspection script — run this once after downloading your
Roboflow dataset, BEFORE starting a long training run.

Tells you:
  - class names and how many there are
  - how many images are in train/valid/test
  - how many labeled instances exist per class (the number that actually
    matters for accuracy -- aim for enough per class, not just enough images)

Usage:
  python inspect_dataset.py --data_yaml dataset/data.yaml
"""

import argparse
import os
from collections import Counter

import yaml


def load_data_yaml(path):
    with open(path, "r") as f:
        return yaml.safe_load(f)


def count_images(folder):
    if not os.path.isdir(folder):
        return 0
    exts = (".jpg", ".jpeg", ".png")
    return len([f for f in os.listdir(folder) if f.lower().endswith(exts)])


def count_instances_per_class(labels_folder, class_names):
    """
    YOLO label files are .txt, one line per object:
      <class_id> <x_center> <y_center> <width> <height>
    We just need the first number on each line.
    """
    counts = Counter()
    if not os.path.isdir(labels_folder):
        return counts
    for fname in os.listdir(labels_folder):
        if not fname.endswith(".txt"):
            continue
        with open(os.path.join(labels_folder, fname), "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                class_id = int(line.split()[0])
                if 0 <= class_id < len(class_names):
                    counts[class_names[class_id]] += 1
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_yaml", default="dataset/data.yaml")
    # parse_known_args ignores extra args Colab/Jupyter injects (like -f kernel.json)
    args, _unknown = parser.parse_known_args()

    data_yaml_dir = os.path.dirname(os.path.abspath(args.data_yaml))
    config = load_data_yaml(args.data_yaml)

    class_names = config.get("names", [])
    if isinstance(class_names, dict):  # some exports use {0: "name", 1: "name"} format
        class_names = [class_names[i] for i in sorted(class_names.keys())]

    print("=" * 50)
    print(f"Classes ({len(class_names)}): {class_names}")
    print("=" * 50)

    for split in ["train", "val", "valid", "test"]:
        split_key = split if split in config else None
        if split_key is None:
            continue
        images_path = config[split_key]
        # Roboflow yaml paths are often relative -- resolve against data.yaml's location
        images_path = os.path.normpath(os.path.join(data_yaml_dir, images_path))
        labels_path = images_path.replace("images", "labels")

        img_count = count_images(images_path)
        if img_count == 0:
            continue

        print(f"\n[{split}] images: {img_count}")
        instance_counts = count_instances_per_class(labels_path, class_names)
        total_instances = sum(instance_counts.values())
        print(f"[{split}] total labeled instances: {total_instances}")
        for cls in class_names:
            n = instance_counts.get(cls, 0)
            flag = "  <-- LOW, may need more data" if n < 200 and split == "train" else ""
            print(f"    {cls:25s}: {n}{flag}")


if __name__ == "__main__":
    main()
