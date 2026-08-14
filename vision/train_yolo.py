"""
YOLOv8 training script for PPE / hazard detection.

Merged dataset classes (from vision/dataset/data.yaml):
  Excavator, Gloves, Hardhat, Ladder, Mask, NO-Hardhat, NO-Mask,
  NO-Safety Vest, Person, SUV, Safety Cone, Safety Vest, bus,
  dump truck, fire hydrant, machinery, mini-van, sedan, semi,
  trailer, truck and trailer, truck, van, vehicle, wheel loader,
  Fall-Detected

Install: pip install ultralytics requests
"""

from ultralytics import YOLO

# ---------------- Config ----------------
# Core (10 classes, Fall undersampled) — use for retrain after prepare_core_dataset.py
DATA_YAML_PATH = "dataset_core/data.yaml"
# Full merged 26-class set (old):
# DATA_YAML_PATH = "dataset/data.yaml"
MODEL_SIZE = "yolov8s.pt"
EPOCHS = 120
IMG_SIZE = 640
BATCH_SIZE = 16
PROJECT_NAME = "safety_detection"
RUN_NAME = "ppe_fall_run1"

BACKEND_DETECTIONS_URL = "http://127.0.0.1:8000/detections"

# Exact names from merged data.yaml — used only for print prefixes
HAZARD_CLASSES = {"Fall-Detected"}
VIOLATION_CLASSES = {"NO-Hardhat", "NO-Safety Vest", "NO-Mask"}

# YOLO class name → backend DetectionIn.violation_type (do not change backend)
VIOLATION_TYPE_MAP = {
    "Fall-Detected": "fall",
    "NO-Hardhat": "no_helmet",
    "NO-Safety Vest": "no_vest",
    "NO-Mask": "no_mask",
}
# -----------------------------------------


def format_detection_label(cls_name: str) -> str:
    if cls_name in HAZARD_CLASSES:
        return f"HAZARD: {cls_name}"
    if cls_name in VIOLATION_CLASSES:
        return f"VIOLATION: {cls_name}"
    return f"Detected: {cls_name}"


def post_detection_to_backend(cls_name: str, confidence: float) -> None:
    """
    POST alert-relevant detections to FastAPI /detections.
    Payload shape must stay: {violation_type: str, confidence: float}.
    """
    violation_type = VIOLATION_TYPE_MAP.get(cls_name)
    if violation_type is None:
        return
    try:
        import requests

        requests.post(
            BACKEND_DETECTIONS_URL,
            json={"violation_type": violation_type, "confidence": float(confidence)},
            timeout=2.0,
        )
    except Exception as exc:
        # Don't crash inference if backend is down
        print(f"Backend POST failed ({violation_type}): {exc}")


def train():
    model = YOLO(MODEL_SIZE)

    results = model.train(
        data=DATA_YAML_PATH,
        epochs=EPOCHS,
        imgsz=IMG_SIZE,
        batch=BATCH_SIZE,
        project=PROJECT_NAME,
        name=RUN_NAME,
        patience=20,
        close_mosaic=10,
        plots=True,
        # Windows: default workers=8 re-imports torch in each spawn and blows the page file
        workers=0,
    )
    return model, results


def validate(model):
    metrics = model.val()
    print(f"mAP50: {metrics.box.map50:.3f}")
    print(f"mAP50-95: {metrics.box.map:.3f}")
    return metrics


DEFAULT_WEIGHTS = "runs/detect/safety_detection/ppe_fall_run1-4/weights/best.pt"


def run_test_set(model_path=DEFAULT_WEIGHTS, conf_threshold=0.5, max_print=40):
    """
    Evaluate on the dataset test split (no webcam / no GUI).
    Prints per-class metrics, then sample HAZARD:/VIOLATION: labels,
    and saves annotated prediction images under runs/detect/predict*.
    """
    model = YOLO(model_path)

    print("=" * 50)
    print("Test-set metrics")
    print("=" * 50)
    metrics = model.val(
        data=DATA_YAML_PATH,
        split="test",
        imgsz=IMG_SIZE,
        batch=BATCH_SIZE,
        workers=0,
        plots=True,
    )
    print(f"mAP50: {metrics.box.map50:.3f}")
    print(f"mAP50-95: {metrics.box.map:.3f}")

    print("\n" + "=" * 50)
    print("Sample detections on test images (saved to disk)")
    print("=" * 50)
    # Prefer the test split of whatever DATA_YAML_PATH points at
    import yaml
    from pathlib import Path

    with open(DATA_YAML_PATH, "r", encoding="utf-8") as f:
        data_cfg = yaml.safe_load(f)
    root = Path(data_cfg.get("path", Path(DATA_YAML_PATH).resolve().parent))
    test_rel = data_cfg.get("test", "test/images")
    test_images = Path(test_rel) if Path(test_rel).is_absolute() else root / test_rel

    results = model.predict(
        source=str(test_images),
        conf=conf_threshold,
        imgsz=IMG_SIZE,
        save=True,
        workers=0,
        verbose=False,
    )

    printed = 0
    for r in results:
        if r.boxes is None or len(r.boxes) == 0:
            continue
        img_name = getattr(r, "path", "?")
        for box in r.boxes:
            cls_name = model.names[int(box.cls[0])]
            confidence = float(box.conf[0])
            print(f"{img_name}: {format_detection_label(cls_name)} ({confidence:.2f})")
            post_detection_to_backend(cls_name, confidence)
            printed += 1
            if printed >= max_print:
                print(f"... stopped after {max_print} printed detections")
                print(f"Annotated images: {r.save_dir}")
                return metrics
    if results:
        print(f"Annotated images: {results[0].save_dir}")
    return metrics


def run_webcam_inference(model_path=DEFAULT_WEIGHTS, conf_threshold=0.5):
    """
    Runs the trained model on a live webcam feed, prints HAZARD:/VIOLATION:,
    and POSTs mapped detections to FastAPI /detections.
    GUI needs opencv-python (not headless); if imshow fails, still POSTs/prints.
    """
    import cv2

    model = YOLO(model_path)
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("Could not open webcam")
        return

    show_gui = True
    print("Press 'q' to quit (if GUI available)")
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        results = model.predict(frame, conf=conf_threshold, verbose=False)
        annotated_frame = results[0].plot()

        for box in results[0].boxes:
            cls_name = model.names[int(box.cls[0])]
            confidence = float(box.conf[0])
            print(f"{format_detection_label(cls_name)} ({confidence:.2f})")
            post_detection_to_backend(cls_name, confidence)

        if show_gui:
            try:
                cv2.imshow("Safety Detection", annotated_frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            except cv2.error:
                show_gui = False
                print("OpenCV GUI unavailable (headless). Continuing with print/POST only.")
                print("Install GUI build: pip uninstall opencv-python-headless -y && pip install opencv-python")

    cap.release()
    if show_gui:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "test":
        run_test_set()
    else:
        model, results = train()
        validate(model)
        print("\nTraining complete. Best weights saved at:")
        print(f"  {PROJECT_NAME}/{RUN_NAME}/weights/best.pt")
        print("\nTest set (no webcam):  python train_yolo.py test")
