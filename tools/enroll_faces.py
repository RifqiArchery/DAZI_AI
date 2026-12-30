"""Build ArcFace identity templates from data/known_faces/<person_name>/*.jpg."""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from insightface.app import FaceAnalysis

ROOT = Path(__file__).resolve().parents[1]
FACES_DIR = ROOT / "data" / "known_faces"
OUTPUT = ROOT / "data" / "face_database.json"
MODEL_NAME = "buffalo_l"


def normalize(vector):
    vector = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm > 1e-12 else None


def main():
    app = FaceAnalysis(name=MODEL_NAME, providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=(320, 320))
    database = {}

    if not FACES_DIR.exists():
        raise SystemExit(f"Folder tidak ditemukan: {FACES_DIR}")

    for person_dir in sorted(p for p in FACES_DIR.iterdir() if p.is_dir()):
        embeddings = []
        for image_path in sorted(person_dir.iterdir()):
            if image_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp"}:
                continue
            image = cv2.imread(str(image_path))
            if image is None:
                print(f"[SKIP] Tidak bisa membaca: {image_path}")
                continue
            faces = app.get(image)
            if not faces:
                print(f"[SKIP] Wajah tidak terdeteksi: {image_path}")
                continue
            best = max(faces, key=lambda item: float(getattr(item, "det_score", 0.0)))
            embedding = normalize(best.embedding)
            if embedding is not None:
                embeddings.append(embedding)

        if embeddings:
            template = normalize(np.mean(np.stack(embeddings), axis=0))
            database[person_dir.name] = template.tolist()
            print(f"[ENROLLED] {person_dir.name}: {len(embeddings)} foto")
        else:
            print(f"[WARNING] Tidak ada embedding valid untuk {person_dir.name}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(database, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] {len(database)} identitas disimpan ke {OUTPUT}")


if __name__ == "__main__":
    main()
