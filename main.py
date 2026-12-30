import cv2
import threading
import time
import queue

from core.config import config
from vision.camera import DaziCamera
from vision.tracker import DaziFaceTracker
from vision.pose_detector import PoseDetector
from robot.servo import DaziServoController
from voice.engine import DaziVoiceEngine
from core.greeting_manager import GreetingManager
from core.target_lock import TargetLockManager
from vision.face_recognition import InsightFaceRecognizer


class DaziMain:
    def __init__(self):
        print("\\n================================")
        print("       DAZI AI ROBOT SYSTEM")
        print("================================")
        self.running = False
        self.camera = self.robot = self.tracker = self.voice = None
        self.voice_thread = None
        self.pose_detector = self.greeting = None
        self.target_lock = None
        self.face_recognizer = None
        self.identity_result = {"name": None, "known": False, "similarity": 0.0}
        self.greeting_queue = queue.Queue(maxsize=3)
        self.greeting_thread = None
        self.greeting_worker_running = False
        self.status_lock = threading.Lock()
        self.status = {
            "voice": "Standby", "face": False, "pose": False,
            "fps": 0.0, "visitor": "—"
        }

    def set_voice_status(self, state):
        with self.status_lock:
            self.status["voice"] = state

    def initialize(self):
        print("[SYSTEM] Initializing modules...")
        self.camera = DaziCamera()
        self.robot = DaziServoController()
        self.tracker = DaziFaceTracker(self.robot)
        self.voice = DaziVoiceEngine(status_callback=self.set_voice_status)

        pose_settings = config.get("pose") or {}
        greeting_settings = config.get("greeting") or {}
        self.pose_detector = PoseDetector(
            model_path=pose_settings.get(
                "model_path", "models/pose/pose_landmarker_lite.task"
            ),
            num_poses=pose_settings.get("num_poses", 5),
            min_pose_detection_confidence=pose_settings.get(
                "min_pose_detection_confidence", 0.5
            ),
            min_pose_presence_confidence=pose_settings.get(
                "min_pose_presence_confidence", 0.5
            ),
            min_tracking_confidence=pose_settings.get(
                "min_tracking_confidence", 0.5
            ),
            keypoint_confidence=pose_settings.get("keypoint_confidence", 0.35),
            min_bbox_landmarks=pose_settings.get("min_bbox_landmarks", 4),
        )
        self.greeting = GreetingManager(greeting_settings)
        self.target_lock = TargetLockManager(config.get("target_lock") or {})
        self.face_recognizer = InsightFaceRecognizer(config.get("face_recognition") or {})
        self.camera.open()
        print("[SYSTEM] All modules initialized.")

    def start_voice(self):
        self.voice_thread = threading.Thread(
            target=self.voice.run, name="DAZI-VOICE", daemon=True
        )
        self.voice_thread.start()

    def start_greeting_worker(self):
        self.greeting_worker_running = True
        self.greeting_thread = threading.Thread(
            target=self._greeting_worker, name="DAZI-GREETING-TTS", daemon=True
        )
        self.greeting_thread.start()

    def _greeting_worker(self):
        while self.greeting_worker_running:
            try:
                message = self.greeting_queue.get(timeout=0.25)
            except queue.Empty:
                continue
            if message is None:
                self.greeting_queue.task_done()
                break
            try:
                self.voice.tts.speak(message)
            except Exception as error:
                print("[GREETING TTS ERROR]", error)
            finally:
                self.greeting_queue.task_done()

    def _queue_greeting(self, message):
        if message:
            try:
                self.greeting_queue.put_nowait(message)
                print("[GREETING] Greeting queued for TTS.")
            except queue.Full:
                print("[GREETING] TTS queue full; greeting skipped.")

    
    @staticmethod
    def _draw_monitor(frame, data, robot):
        h, w = frame.shape[:2]

        panel_w = min(340, w - 20)
        panel_h = 205
        x, y = w - panel_w - 10, 10

        # Background transparan
        overlay = frame.copy()
        cv2.rectangle(
            overlay,
            (x, y),
            (x + panel_w, y + panel_h),
            (12, 14, 24),
            -1
        )

        cv2.addWeighted(
            overlay, 0.80,
            frame, 0.20,
            0, frame
        )

        # Data posisi wajah
        face_xy = data.get("face_xy")
        if data.get("face") and isinstance(face_xy, dict):
            face_text = (
                f"Face Position   : X={face_xy.get('x', 0)} "
                f"Y={face_xy.get('y', 0)}"
            )
        else:
            face_text = "Face Position   : Not available"

        # Data servo aktual dari controller
        servo = getattr(robot, "last_angles", {})

        if not isinstance(servo, dict):
            servo = {}

        eye_h = servo.get("eye_horizontal", "--")
        eye_v = servo.get("eye_vertical", "--")
        neck_h = servo.get("neck_horizontal", "--")
        neck_v = servo.get("neck_vertical", "--")

        lines = [
            "DAZI SYSTEM MONITOR",
            f"FPS             : {data.get('fps', 0):.1f}",
            f"Face            : {'DETECTED' if data.get('face') else 'NOT DETECTED'}",
            face_text,
            f"Pose            : {'DETECTED' if data.get('pose') else 'NOT DETECTED'}",
            f"Eye Servo       : H={eye_h} V={eye_v}",
            f"Neck Servo      : H={neck_h} V={neck_v}",
            f"Voice           : {data.get('voice', 'Standby').upper()}",
            f"Visitor         : {data.get('visitor', '—')}"
        ]

        for i, line in enumerate(lines):
            color = (
                (120, 235, 255)
                if i == 0
                else (235, 240, 248)
            )

            cv2.putText(
                frame,
                line,
                (x + 12, y + 24 + i * 21),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.43,
                color,
                1,
                cv2.LINE_AA
            )

        return frame


    @staticmethod
    def _face_for_target(faces, target):
        if target is None:
            return None
        x1, y1, x2, y2 = target.get("bbox", (0, 0, 0, 0))
        candidates = [
            face for face in (faces or [])
            if x1 <= face.get("center_x", -1) <= x2
            and y1 <= face.get("center_y", -1) <= y2
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda item: item["width"] * item["height"])

    def run_vision(self):
        print("[VISION] Main display + debug camera started. Tekan Q untuk keluar.")
        cv2.namedWindow("DAZI - Main Display", cv2.WINDOW_NORMAL)
        cv2.namedWindow("DAZI - Debug Camera", cv2.WINDOW_NORMAL)
        if config.get("ui.main_fullscreen", True):
            cv2.setWindowProperty(
                "DAZI - Main Display", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN
            )

        last_time = time.monotonic()
        fps = 0.0

        while self.running:
            ret, raw_frame = self.camera.camera.read()
            if not ret:
                print("[VISION ERROR] Failed to read frame.")
                time.sleep(0.1)
                continue

            # MAIN: untouched camera image, no boxes, labels or keypoints.
            main_frame = raw_frame.copy()

            # DEBUG: all overlays are drawn on a separate copy from the same camera frame.
            debug_frame = raw_frame.copy()
            faces = self.camera.detector.detect(raw_frame)
            debug_frame = self.camera.process_frame(debug_frame, faces)
            debug_frame, people = self.pose_detector.detect(debug_frame, draw=True)

            target_result = self.target_lock.update(
                people, raw_frame.shape[1], raw_frame.shape[0]
            ) if self.target_lock else {"state": "SEARCHING", "target": None}
            target = target_result.get("target") if target_result.get("locked") else None

            # Associate a detected face with the locked pose target only.
            target_face = self._face_for_target(faces, target)
            if target is not None and target_face is not None and self.face_recognizer:
                self.identity_result = self.face_recognizer.recognize(raw_frame, target_face)
            elif target is None:
                self.identity_result = {"name": None, "known": False, "similarity": 0.0}
                if self.face_recognizer:
                    self.face_recognizer.clear_result()

            # Servo tracking is restricted to the face inside the locked person's box.
            if self.camera.face_tracking:
                self.tracker.update(
                    faces, raw_frame.shape[1], raw_frame.shape[0], target=target
                )

            # Greeting logic receives only the locked visitor and its matched identity.
            greeting_people = [target] if target is not None and target_face is not None else []
            greeting_result = self.greeting.update(
                greeting_people, identity=self.identity_result
            )
            if greeting_result.get("greeting"):
                self._queue_greeting(greeting_result["greeting"])

            nearest = greeting_result.get("nearest")
            now = time.monotonic()
            delta = now - last_time
            last_time = now
            if delta > 0:
                instant_fps = 1.0 / delta
                fps = instant_fps if fps == 0 else (0.85 * fps + 0.15 * instant_fps)

            with self.status_lock:
                self.status.update({
                    "fps": fps,
                    "face": bool(faces),
                    "pose": bool(people),
                    "visitor": (
                        f"{self.identity_result['name']} | LOCKED"
                        if self.identity_result.get("known")
                        else target_result.get("state", "SEARCHING")
                    ),
                    "face_xy": getattr(self.tracker, "last_face", None)
                })

                status_snapshot = dict(self.status)

            self._draw_monitor(debug_frame, status_snapshot, self.robot)
            self.robot.read_response()

            cv2.imshow("DAZI - Main Display", main_frame)
            cv2.imshow("DAZI - Debug Camera", debug_frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    def start(self):
        try:
            self.initialize()
            self.running = True
            self.start_greeting_worker()
            self.start_voice()
            self.run_vision()
        except KeyboardInterrupt:
            print("\\n[SYSTEM] Shutdown requested.")
        except Exception as error:
            import traceback
            print("\\n[SYSTEM ERROR]", repr(error))
            traceback.print_exc()
        finally:
            self.shutdown()

    def shutdown(self):
        print("\\n[SYSTEM] Shutting down DAZI...")
        self.running = False
        if self.voice:
            self.voice.stop()
        self.greeting_worker_running = False
        try:
            self.greeting_queue.put_nowait(None)
        except queue.Full:
            pass
        if self.greeting_thread and self.greeting_thread.is_alive():
            self.greeting_thread.join(timeout=2.0)
        if self.tracker:
            try:
                self.tracker.reset()
            except Exception as error:
                print("[TRACKER ERROR]", error)
        if self.pose_detector:
            self.pose_detector.close()
        if self.face_recognizer:
            self.face_recognizer.close()
        if self.target_lock:
            self.target_lock.reset()
        if self.camera:
            self.camera.close()
        if self.robot:
            self.robot.close()
        cv2.destroyAllWindows()
        print("[SYSTEM] DAZI SHUTDOWN COMPLETE.")


if __name__ == "__main__":
    DaziMain().start()
