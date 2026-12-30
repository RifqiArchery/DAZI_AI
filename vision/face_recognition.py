"""InsightFace/ArcFace identity matching for the currently locked DAZI visitor."""
from __future__ import annotations

import json
import time
from pathlib import Path

import cv2
import numpy as np


class InsightFaceRecognizer:
    def __init__(self, settings=None):
        settings = settings or {}
        self.enabled = bool(settings.get("enabled", True))
        self.model_name = str(settings.get("model_name", "buffalo_l"))
        self.det_size = tuple(settings.get("det_size", [320, 320]))
        self.threshold = float(settings.get("similarity_threshold", 0.45))
        self.interval = max(0.1, float(settings.get("recognition_interval", 0.5)))
        self.database_path = self._project_path(
            settings.get("database_path", "data/face_database.json")
        )
        self.last_run = 0.0
        self.last_result = {"name": None, "known": False, "similarity": 0.0}
        self.app = None
        self.database = {}

        if not self.enabled:
            print("[FACE ID] Recognition disabled.")
            return

        try:
            from insightface.app import FaceAnalysis
        except ImportError as exc:
            raise RuntimeError(
                "InsightFace belum terpasang. Jalankan: "
                "pip install insightface onnxruntime"
            ) from exc

        # CPU provider is the most predictable option on Windows and avoids
        # requiring CUDA/cuDNN matching the user's GPU driver.
        self.app = FaceAnalysis(
            name=self.model_name,
            providers=["CPUExecutionProvider"],
        )
        self.app.prepare(ctx_id=-1, det_size=self.det_size)
        self._load_database()
        print(
            f"[FACE ID] InsightFace READY | model={self.model_name} "
            f"| identities={len(self.database)}"
        )

    @staticmethod
    def _project_path(value):
        path = Path(value).expanduser()
        if path.is_absolute():
            return path
        return Path(__file__).resolve().parents[1] / path

    @staticmethod
    def _normalize(vector):
        vector = np.asarray(vector, dtype=np.float32).reshape(-1)
        norm = float(np.linalg.norm(vector))
        if norm <= 1e-12:
            return None
        return vector / norm

    def _load_database(self):
        if not self.database_path.exists():
            self.database = {}
            return
        try:
            raw = json.loads(self.database_path.read_text(encoding="utf-8"))
            self.database = {}
            for name, vector in raw.items():
                normalized = self._normalize(vector)
                if normalized is not None:
                    self.database[str(name)] = normalized
        except (OSError, ValueError, TypeError) as exc:
            raise RuntimeError(
                f"Database wajah tidak dapat dibaca: {self.database_path}: {exc}"
            ) from exc

    @staticmethod
    def _inside_target(face, target):
        if not target:
            return True
        x1, y1, x2, y2 = target.get("bbox", (0, 0, 0, 0))
        cx = face["center_x"]
        cy = face["center_y"]
        return x1 <= cx <= x2 and y1 <= cy <= y2

    def recognize(self, frame, face_box, now=None):
        """Recognize only the Haar face box already associated with locked target."""
        if not self.enabled or self.app is None or face_box is None:
            return dict(self.last_result)

        now = time.monotonic() if now is None else float(now)
        if now - self.last_run < self.interval:
            return dict(self.last_result)
        self.last_run = now

        h, w = frame.shape[:2]
        x1 = max(0, int(face_box["x"]))
        y1 = max(0, int(face_box["y"]))
        x2 = min(w, x1 + int(face_box["width"]))
        y2 = min(h, y1 + int(face_box["height"]))
        if x2 <= x1 or y2 <= y1:
            return dict(self.last_result)

        crop = frame[y1:y2, x1:x2]
        if crop.size == 0 or min(crop.shape[:2]) < 40:
            return dict(self.last_result)

        detected = self.app.get(crop)
        if not detected:
            self.last_result = {"name": None, "known": False, "similarity": 0.0}
            return dict(self.last_result)

        # Haar has already localized the target face; use the strongest
        # InsightFace detection within that crop.
        detected_face = max(
            detected,
            key=lambda item: float(getattr(item, "det_score", 0.0))
        )
        embedding = self._normalize(detected_face.embedding)
        if embedding is None or not self.database:
            self.last_result = {"name": None, "known": False, "similarity": 0.0}
            return dict(self.last_result)

        best_name, best_score = None, -1.0
        for name, known_embedding in self.database.items():
            if known_embedding.shape != embedding.shape:
                continue
            score = float(np.dot(embedding, known_embedding))
            if score > best_score:
                best_name, best_score = name, score

        known = best_name is not None and best_score >= self.threshold
        self.last_result = {
            "name": best_name if known else None,
            "known": bool(known),
            "similarity": max(0.0, best_score),
        }
        return dict(self.last_result)

    def clear_result(self):
        self.last_result = {"name": None, "known": False, "similarity": 0.0}
        self.last_run = 0.0

    def close(self):
        self.app = None
        print("[FACE ID] InsightFace closed.")
