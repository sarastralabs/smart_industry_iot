"""
Dataset visualization script -- run after inspect_dataset.py confirms
the dataset loads correctly.

Produces:
  1. A bar chart of instance counts per class (train split)
  2. A grid of sample images with bounding boxes drawn, so you can
     visually confirm the labels actually make sense (boxes on the
     right objects, not misaligned or on the wrong class)

Usage (Colab):
  %%writefile visualize_dataset.py
  <paste this whole file>

  then in the next cell:
  !python visualize_dataset.py --data_yaml dataset/data.yaml --split train --n_samples 9
"""

import argparse
import os
import random
from collections import Counter

import matplotlib.pyplot as plt
import matplotlib.patches as patches
import yaml
from PIL import Image


def load_data_yaml(path):
    with open(path, "r") as f:
        return yaml.safe_load(f)


def get_class_names(config):
    class_names = config.get("names", [])
    if isinstance(class_names, dict):
        class_names = [class_names[i] for i in sorted(class_names.keys())]
    return class_names


def resolve_split_path(config, data_yaml_dir, split):
    if split not in config:
        return None, None
    images_path = os.path.normpath(os.path.join(data_yaml_dir, config[split]))
    labels_path = images_path.replace("images", "labels")
    return images_path, labels_path


def read_yolo_labels(label_file):
    """Returns list of (class_id, x_center, y_center, width, height), all normalized 0-1."""
    boxes = []
    if not os.path.exists(label_file):
        return boxes
    with open(label_file, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) != 5:
                continue
            class_id, x, y, w, h = parts
            boxes.append((int(class_id), float(x), float(y), float(w), float(h)))
    return boxes


def plot_class_distribution(images_path, labels_path, class_names, save_path="class_distribution.png"):
    counts = Counter()
    for fname in os.listdir(labels_path):
        if not fname.endswith(".txt"):
            continue
        for class_id, *_ in read_yolo_labels(os.path.join(labels_path, fname)):
            if 0 <= class_id < len(class_names):
                counts[class_names[class_id]] += 1

    names = list(counts.keys())
    values = [counts[n] for n in names]

    plt.figure(figsize=(10, 5))
    bars = plt.bar(names, values, color="#4C72B0")
    plt.xticks(rotation=45, ha="right")
    plt.ylabel("Number of labeled instances")
    plt.title("Class distribution (training set)")
    for bar, val in zip(bars, values):
        plt.text(bar.get_x() + bar.get_width() / 2, val, str(val), ha="center", va="bottom", fontsize=8)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.show()
    print(f"Saved class distribution chart to {save_path}")


def plot_sample_images(images_path, labels_path, class_names, n_samples=9, save_path="sample_images.png"):
    image_files = [f for f in os.listdir(images_path) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
    if len(image_files) == 0:
        print(f"No images found in {images_path}")
        return

    sample_files = random.sample(image_files, min(n_samples, len(image_files)))
    cols = 3
    rows = (len(sample_files) + cols - 1) // cols

    # Distinct colors per class so boxes are easy to tell apart
    color_cycle = plt.cm.tab10.colors

    fig, axes = plt.subplots(rows, cols, figsize=(5 * cols, 5 * rows))
    axes = axes.flatten() if rows * cols > 1 else [axes]

    for ax, img_file in zip(axes, sample_files):
        img_path = os.path.join(images_path, img_file)
        label_path = os.path.join(labels_path, os.path.splitext(img_file)[0] + ".txt")

        img = Image.open(img_path)
        img_w, img_h = img.size
        ax.imshow(img)

        boxes = read_yolo_labels(label_path)
        for class_id, x_c, y_c, w, h in boxes:
            # convert normalized YOLO format to pixel corner coordinates
            box_w = w * img_w
            box_h = h * img_h
            x_min = (x_c * img_w) - box_w / 2
            y_min = (y_c * img_h) - box_h / 2

            color = color_cycle[class_id % len(color_cycle)]
            rect = patches.Rectangle((x_min, y_min), box_w, box_h, linewidth=2, edgecolor=color, facecolor="none")
            ax.add_patch(rect)

            label = class_names[class_id] if 0 <= class_id < len(class_names) else str(class_id)
            ax.text(x_min, max(y_min - 5, 0), label, color="white", fontsize=8,
                     bbox=dict(facecolor=color, alpha=0.8, pad=1))

        ax.set_title(img_file, fontsize=8)
        ax.axis("off")

    # hide any unused subplot slots
    for ax in axes[len(sample_files):]:
        ax.axis("off")

    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.show()
    print(f"Saved sample image grid to {save_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_yaml", default="dataset/data.yaml")
    parser.add_argument("--split", default="train", choices=["train", "val", "valid", "test"])
    parser.add_argument("--n_samples", type=int, default=9)
    args, _unknown = parser.parse_known_args()

    data_yaml_dir = os.path.dirname(os.path.abspath(args.data_yaml))
    config = load_data_yaml(args.data_yaml)
    class_names = get_class_names(config)

    images_path, labels_path = resolve_split_path(config, data_yaml_dir, args.split)
    if images_path is None:
        print(f"Split '{args.split}' not found in data.yaml. Available keys: {list(config.keys())}")
        return

    print(f"Classes: {class_names}")
    print(f"Visualizing split: {args.split}  |  images: {images_path}")

    plot_class_distribution(images_path, labels_path, class_names)
    plot_sample_images(images_path, labels_path, class_names, n_samples=args.n_samples)


if __name__ == "__main__":
    main()
