
import cv2

from core.config import config
from vision.face_detection import FaceDetector
from robot.servo import DaziServoController
from vision.tracker import DaziFaceTracker


class DaziCamera:

    def __init__(self):
        settings = config.get("vision")

        if not settings["enabled"]:
            raise RuntimeError("Vision is disabled.")

        self.camera_index = settings["camera_index"]
        self.width = settings["resolution_width"]
        self.height = settings["resolution_height"]
        self.fps = settings["fps"]

        self.show_camera = settings["show_camera"]
        self.face_tracking = settings["face_tracking"]

        self.camera = None
        self.detector = FaceDetector()

        print("[CAMERA] DAZI Camera READY")

    def open(self):
        self.camera = cv2.VideoCapture(self.camera_index)

        self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.camera.set(cv2.CAP_PROP_FPS, self.fps)

        if not self.camera.isOpened():
            raise RuntimeError("Cannot open camera.")

        print("[CAMERA] Camera connected.")

    def process_frame(self, frame, faces):
        if self.face_tracking:
            for face in faces:
                x = face["x"]
                y = face["y"]
                w = face["width"]
                h = face["height"]

                cv2.rectangle(
                    frame,
                    (x, y),
                    (x + w, y + h),
                    (0, 255, 0),
                    2
                )

                cv2.circle(
                    frame,
                    (face["center_x"], face["center_y"]),
                    5,
                    (0, 0, 255),
                    -1
                )

        return frame

    def run(self):
        robot = None
        tracker = None

        try:
            self.open()

            robot = DaziServoController()
            tracker = DaziFaceTracker(robot)

            while True:
                ret, frame = self.camera.read()

                if not ret:
                    print("[VISION ERROR] Failed to read camera")
                    break

                # Deteksi wajah satu kali per frame
                faces = self.detector.detect(frame)

                # Face Tracking dan kontrol servo
                if self.face_tracking:
                    tracker.update(
                        faces,
                        frame.shape[1],
                        frame.shape[0]
                    )

                # Baca respons dari ESP32
                robot.read_response()

                # Gambar hasil deteksi
                frame = self.process_frame(frame, faces)

                if self.show_camera:
                    cv2.imshow("DAZI Vision", frame)

                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break

        except KeyboardInterrupt:
            print("[VISION] Stopped by user")

        finally:
            if tracker:
                tracker.reset()

            if robot:
                robot.close()

            self.close()

    def close(self):
        if self.camera:
            self.camera.release()
            self.camera = None

        cv2.destroyAllWindows()
        print("[CAMERA] Camera closed.")


if __name__ == "__main__":
    camera = DaziCamera()
    camera.run()
