import time
from core.config import config


class DaziFaceTracker:
    def __init__(self, robot):
        self.robot = robot
        settings = config.get("vision") or {}
        tracking = config.get("tracking") or {}

        self.enabled = bool(tracking.get("enabled", True))
        self.deadzone = float(tracking.get("center_deadzone", 0.08))
        self.eye_h_range = float(tracking.get("eye_horizontal_range", 25))
        self.eye_v_range = float(tracking.get("eye_vertical_range", 15))
        self.neck_h_range = float(tracking.get("neck_horizontal_range", 45))
        self.neck_v_range = float(tracking.get("neck_vertical_range", 25))
        self.invert_h = bool(tracking.get("invert_horizontal", False))
        self.invert_v = bool(tracking.get("invert_vertical", False))
        self.update_interval = float(tracking.get("update_interval", 0.08))

        self.last_update = 0.0
        self.face_was_detected = False
        self.last_face = None
        self.last_servo = {
            "eye_h": 90, "eye_v": 90, "neck_h": 90, "neck_v": 90
        }
        print("[TRACKER] Face Tracker READY")

    @staticmethod
    def clamp(value, minimum, maximum):
        return max(minimum, min(maximum, value))

    def calculate_axis(self, error, eye_range, neck_range, invert):
        if invert:
            error *= -1
        desired = error * (eye_range + neck_range)
        eye_offset = self.clamp(desired, -eye_range, eye_range)
        neck_offset = self.clamp(desired - eye_offset, -neck_range, neck_range)
        return int(round(90 + eye_offset)), int(round(90 + neck_offset))

    @staticmethod
    def _face_in_target(face, target):
        if target is None:
            return False
        x1, y1, x2, y2 = target.get("bbox", (0, 0, 0, 0))
        cx, cy = face["center_x"], face["center_y"]
        return x1 <= cx <= x2 and y1 <= cy <= y2

    def update(self, faces, frame_width, frame_height, target=None):
        if not self.enabled:
            return

        # Fail closed: never track an arbitrary face while no person is locked.
        candidates = [
            face for face in (faces or [])
            if self._face_in_target(face, target)
        ] if target is not None else []

        if not candidates:
            if self.face_was_detected:
                print("[TRACKER] Locked target face lost - returning to center")
                self.reset()
            self.face_was_detected = False
            return

        now = time.monotonic()
        if now - self.last_update < self.update_interval:
            return
        self.last_update = now
        self.face_was_detected = True

        face = max(candidates, key=lambda item: item["width"] * item["height"])
        face_x, face_y = face["center_x"], face["center_y"]
        self.last_face = {"x": int(face_x), "y": int(face_y)}

        error_x = self.clamp((face_x - frame_width / 2) / max(1, frame_width / 2), -1, 1)
        error_y = self.clamp((face_y - frame_height / 2) / max(1, frame_height / 2), -1, 1)
        if abs(error_x) < self.deadzone:
            error_x = 0
        if abs(error_y) < self.deadzone:
            error_y = 0

        eye_h, neck_h = self.calculate_axis(
            error_x, self.eye_h_range, self.neck_h_range, self.invert_h
        )
        eye_v, neck_v = self.calculate_axis(
            error_y, self.eye_v_range, self.neck_v_range, self.invert_v
        )
        self.last_servo = {
            "eye_h": eye_h, "eye_v": eye_v,
            "neck_h": neck_h, "neck_v": neck_v
        }
        self.robot.move_tracking(eye_h, eye_v, neck_h, neck_v)

    def reset(self):
        self.last_face = None
        self.face_was_detected = False
        self.last_servo = {
            "eye_h": 90, "eye_v": 90, "neck_h": 90, "neck_v": 90
        }
        self.robot.move_tracking(90, 90, 90, 90)
