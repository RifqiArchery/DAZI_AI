
import cv2

from core.config import config


class FaceDetector:

    def __init__(self):

        settings = config.get("vision")

        cascade_path = (
            cv2.data.haarcascades
            + "haarcascade_frontalface_default.xml"
        )

        self.detector = cv2.CascadeClassifier(cascade_path)

        if self.detector.empty():
            raise RuntimeError("Failed to load Haar Cascade.")

        self.scale_factor = settings["detection_scale"]
        self.min_neighbors = settings["min_neighbors"]
        self.min_face_size = settings["min_face_size"]

        self.enabled = settings["face_detection"]

        print("[VISION] Face Detector READY")

    
    def detect(self, frame):

        if not self.enabled:
            return []

        gray = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2GRAY
        )

        # Improve image contrast
        gray = cv2.equalizeHist(gray)

        faces = self.detector.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=9,
            minSize=(100, 100)
        )

        results = []

        for x, y, w, h in faces:

            results.append({
                "x": int(x),
                "y": int(y),
                "width": int(w),
                "height": int(h),
                "center_x": int(x + w // 2),
                "center_y": int(y + h // 2)
            })

        return results

