"""DAZI multi-person pose detector using MediaPipe Pose Landmarker Tasks.

The public interface intentionally matches the previous detector:
    detector = PoseDetector(...)
    annotated_frame, people = detector.detect(frame, draw=True)

Each person dictionary keeps the keys consumed by TargetLockManager,
DaziFaceTracker, and GreetingManager.
"""
from __future__ import annotations

import time
from pathlib import Path

import cv2


class PoseDetector:
    # MediaPipe Pose Landmarker indices (33 landmarks).
    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12

    def __init__(
        self,
        model_path="models/pose/pose_landmarker_lite.task",
        num_poses=5,
        min_pose_detection_confidence=0.5,
        min_pose_presence_confidence=0.5,
        min_tracking_confidence=0.5,
        keypoint_confidence=0.35,
        min_bbox_landmarks=4,
    ):
        try:
            import mediapipe as mp
        except ImportError as exc:
            raise RuntimeError(
                "MediaPipe belum terpasang. Jalankan: pip install mediapipe"
            ) from exc

        self.mp = mp
        self.model_path = self._resolve_model_path(model_path)
        if not self.model_path.is_file():
            raise FileNotFoundError(
                "Model MediaPipe tidak ditemukan: "
                f"{self.model_path}\n"
                "Letakkan pose_landmarker_lite.task di folder models/pose/."
            )

        self.num_poses = max(1, int(num_poses))
        self.keypoint_confidence = float(keypoint_confidence)
        self.min_bbox_landmarks = max(2, int(min_bbox_landmarks))
        self._last_timestamp_ms = -1

        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_path=str(self.model_path)
            ),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=self.num_poses,
            min_pose_detection_confidence=float(min_pose_detection_confidence),
            min_pose_presence_confidence=float(min_pose_presence_confidence),
            min_tracking_confidence=float(min_tracking_confidence),
            output_segmentation_masks=False,
        )
        self.landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(options)
        print(
            f"[POSE] MediaPipe Pose READY | max poses={self.num_poses} "
            f"| model={self.model_path.name}"
        )

    @staticmethod
    def _resolve_model_path(model_path):
        path = Path(model_path).expanduser()
        if path.is_absolute():
            return path
        # Resolve relative paths from the DAZI project root, not the shell cwd.
        project_root = Path(__file__).resolve().parents[1]
        return project_root / path

    @staticmethod
    def _visibility(landmark):
        value = getattr(landmark, "visibility", None)
        if value is None:
            return 1.0
        return float(value)

    def _timestamp_ms(self):
        timestamp = time.monotonic_ns() // 1_000_000
        if timestamp <= self._last_timestamp_ms:
            timestamp = self._last_timestamp_ms + 1
        self._last_timestamp_ms = timestamp
        return int(timestamp)

    def detect(self, frame, draw=True):
        """Return (annotated_frame, people), ordered by shoulder width desc."""
        if frame is None:
            return frame, []

        height, width = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR) if False else rgb
        mp_image = self.mp.Image(
            image_format=self.mp.ImageFormat.SRGB,
            data=rgb,
        )
        result = self.landmarker.detect_for_video(mp_image, self._timestamp_ms())

        people = []
        for pose_index, landmarks in enumerate(result.pose_landmarks or []):
            if len(landmarks) <= self.RIGHT_SHOULDER:
                continue

            left = landmarks[self.LEFT_SHOULDER]
            right = landmarks[self.RIGHT_SHOULDER]
            left_visibility = self._visibility(left)
            right_visibility = self._visibility(right)
            if min(left_visibility, right_visibility) < self.keypoint_confidence:
                continue

            left_px = (float(left.x) * width, float(left.y) * height)
            right_px = (float(right.x) * width, float(right.y) * height)
            dx = right_px[0] - left_px[0]
            dy = right_px[1] - left_px[1]
            shoulder_width = (dx * dx + dy * dy) ** 0.5
            if shoulder_width <= 0:
                continue

            visible_points = [
                (float(point.x) * width, float(point.y) * height)
                for point in landmarks
                if self._visibility(point) >= self.keypoint_confidence
                and -0.25 <= float(point.x) <= 1.25
                and -0.25 <= float(point.y) <= 1.25
            ]
            if len(visible_points) < self.min_bbox_landmarks:
                continue

            x_values = [point[0] for point in visible_points]
            y_values = [point[1] for point in visible_points]
            x1 = max(0, min(width - 1, int(min(x_values))))
            y1 = max(0, min(height - 1, int(min(y_values))))
            x2 = max(x1 + 1, min(width, int(max(x_values)) + 1))
            y2 = max(y1 + 1, min(height, int(max(y_values)) + 1))

            person = {
                "index": pose_index,
                "bbox": (x1, y1, x2, y2),
                "center_x": int((x1 + x2) / 2),
                "center_y": int((y1 + y2) / 2),
                "shoulder_width_px": float(shoulder_width),
                "shoulder_ratio": float(shoulder_width / max(width, 1)),
                "confidence": float(min(left_visibility, right_visibility)),
                "left_shoulder": left_px,
                "right_shoulder": right_px,
            }
            people.append(person)

        # The widest shoulder span is used only while selecting a new target.
        people.sort(key=lambda item: item["shoulder_width_px"], reverse=True)

        if draw:
            for rank, person in enumerate(people):
                x1, y1, x2, y2 = person["bbox"]
                color = (0, 255, 255) if rank == 0 else (180, 180, 180)
                label = (
                    f"{'WIDEST' if rank == 0 else 'CANDIDATE'} "
                    f"shoulder={person['shoulder_width_px']:.0f}px"
                )
                left_point = tuple(int(round(v)) for v in person["left_shoulder"])
                right_point = tuple(int(round(v)) for v in person["right_shoulder"])
                #cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.circle(frame, left_point, 5, (255, 0, 0), -1)
                cv2.circle(frame, right_point, 5, (0, 255, 0), -1)
                cv2.line(frame, left_point, right_point, (0, 255, 255), 2)
                cv2.putText(
                    frame,
                    label,
                    (x1, max(20, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    color,
                    2,
                    cv2.LINE_AA,
                )

        return frame, people

    def close(self):
        if getattr(self, "landmarker", None) is not None:
            self.landmarker.close()
            self.landmarker = None
            print("[POSE] MediaPipe Pose closed.")
