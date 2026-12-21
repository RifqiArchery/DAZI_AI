
import time

from core.config import config


class DaziFaceTracker:

    def __init__(self, robot):
        self.robot = robot

        settings = config.get("vision")
        tracking = settings.get("tracking", {})

        self.enabled = tracking.get("enabled", True)

        self.deadzone = tracking.get("center_deadzone", 0.08)

        self.eye_h_range = tracking.get("eye_horizontal_range", 25)
        self.eye_v_range = tracking.get("eye_vertical_range", 15)

        self.neck_h_range = tracking.get("neck_horizontal_range", 45)
        self.neck_v_range = tracking.get("neck_vertical_range", 25)

        self.invert_h = tracking.get("invert_horizontal", False)
        self.invert_v = tracking.get("invert_vertical", False)

        self.update_interval = tracking.get("update_interval", 0.08)

        self.last_update = 0
        self.face_was_detected = False

        print("[TRACKER] Face Tracker READY")

    def clamp(self, value, minimum, maximum):
        return max(minimum, min(maximum, value))

    def calculate_axis(self, error, eye_range, neck_range, invert):
        if invert:
            error *= -1

        desired = error * (eye_range + neck_range)

        eye_offset = self.clamp(
            desired, -eye_range, eye_range
        )

        neck_offset = self.clamp(
            desired - eye_offset,
            -neck_range,
            neck_range
        )

        eye_angle = int(round(90 + eye_offset))
        neck_angle = int(round(90 + neck_offset))

        return eye_angle, neck_angle

    def update(self, faces, frame_width, frame_height):
        if not self.enabled:
            return

        if not faces:
            if self.face_was_detected:
                print("[TRACKER] Face lost - returning to center")
                self.reset()

            self.face_was_detected = False
            return

        now = time.monotonic()

        if now - self.last_update < self.update_interval:
            return

        self.last_update = now
        self.face_was_detected = True

        face = max(
            faces,
            key=lambda item: item["width"] * item["height"]
        )

        face_x = face["center_x"]
        face_y = face["center_y"]

        error_x = self.clamp(
            (face_x - frame_width / 2) / (frame_width / 2),
            -1, 1
        )

        error_y = self.clamp(
            (face_y - frame_height / 2) / (frame_height / 2),
            -1, 1
        )

        if abs(error_x) < self.deadzone:
            error_x = 0

        if abs(error_y) < self.deadzone:
            error_y = 0

        eye_h, neck_h = self.calculate_axis(
            error_x,
            self.eye_h_range,
            self.neck_h_range,
            self.invert_h
        )

        eye_v, neck_v = self.calculate_axis(
            error_y,
            self.eye_v_range,
            self.neck_v_range,
            self.invert_v
        )

        print(f"\n[TRACKER] Face=({face_x},{face_y})")

        self.robot.move_tracking(
            eye_h,
            eye_v,
            neck_h,
            neck_v
        )

    def reset(self):
        self.robot.move_tracking(90, 90, 90, 90)
