"""Vehicle detection with a pretrained YOLO model (COCO classes)."""

from pathlib import Path

CAR, MOTORCYCLE, BUS, TRUCK = 2, 3, 5, 7
MODEL_NAME = "yolov8s.pt"  # downloaded on first use from Ultralytics' releases
STRONG = 0.5  # "truck" includes vans and pickups; confident boxes skew to lorries


class Detector:
    def __init__(self, model_dir: Path):
        from ultralytics import YOLO

        model_dir.mkdir(parents=True, exist_ok=True)
        self.model = YOLO(str(model_dir / MODEL_NAME))

    def count(self, images, batch=16):
        """Yield (counts dict, truck boxes) per image, in order."""
        for i in range(0, len(images), batch):
            results = self.model.predict(images[i:i + batch], conf=0.3, imgsz=640,
                                         classes=[CAR, MOTORCYCLE, BUS, TRUCK],
                                         verbose=False)
            for res in results:
                cls = [int(c) for c in res.boxes.cls.tolist()]
                conf = res.boxes.conf.tolist()
                counts = {
                    "cars": cls.count(CAR),
                    "trucks": cls.count(TRUCK),
                    "trucks_conf50": sum(c == TRUCK and p >= STRONG for c, p in zip(cls, conf)),
                    "buses": cls.count(BUS),
                    "motorcycles": cls.count(MOTORCYCLE),
                }
                boxes = [[round(v) for v in b] + [round(p, 2)]
                         for b, c, p in zip(res.boxes.xywh.tolist(), cls, conf) if c == TRUCK]
                yield counts, boxes
