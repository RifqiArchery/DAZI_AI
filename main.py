
import cv2
import threading
import time

from core.config import config
from vision.camera import DaziCamera
from vision.tracker import DaziFaceTracker
from robot.servo import DaziServoController
from voice.engine import DaziVoiceEngine


class DaziMain:

    def __init__(self):
        print("\n================================")
        print("       DAZI AI ROBOT SYSTEM")
        print("================================")

        self.running = False

        self.camera = None
        self.robot = None
        self.tracker = None
        self.voice = None
        self.voice_thread = None

    def initialize(self):

        print("\n[SYSTEM] Initializing modules...")

        # 1. Vision
        self.camera = DaziCamera()

        # 2. Robot Controller
        self.robot = DaziServoController()

        # 3. Face Tracker
        self.tracker = DaziFaceTracker(self.robot)

        # 4. Voice Engine
        self.voice = DaziVoiceEngine()

        # 5. Camera
        self.camera.open()

        print("\n[SYSTEM] All modules initialized.")

    def start_voice(self):

        self.voice_thread = threading.Thread(
            target=self.voice.run,
            name="DAZI-VOICE",
            daemon=True
        )

        self.voice_thread.start()

        print("[SYSTEM] Voice thread started.")

    def run_vision(self):
        print("[VISION] Camera loop started.")
        print("[SYSTEM] Tekan Q untuk keluar.")

        while self.running:
            ret, frame = self.camera.camera.read()

            if not ret:
                print("[VISION ERROR] Failed to read frame.")
                time.sleep(0.1)
                continue

            # Deteksi wajah
            faces = self.camera.detector.detect(frame)

            # Proses tampilan kamera
            frame = self.camera.process_frame(frame, faces)

            # Tracking wajah dan kontrol servo
            if self.camera.face_tracking and faces:
                self.tracker.update(
                    faces,
                    frame.shape[1],
                    frame.shape[0]
                )

            # Baca respons ESP32
            self.robot.read_response()

            # Tampilkan kamera
            if self.camera.show_camera:
                cv2.imshow("DAZI AI - Computer Vision", frame)

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    

    
    def start(self):

        try:
            print("[SYSTEM] Starting initialization...")
            self.initialize()
            print("[SYSTEM] Initialization SUCCESS")
            self.running = True
            self.start_voice()
            print("[SYSTEM] Entering vision loop...")
            self.run_vision()
            print("[SYSTEM] Vision loop exited.")
        except KeyboardInterrupt:
            print("\n[SYSTEM] Shutdown requested by user.")
        except Exception as error:
            import traceback
            print("\n[SYSTEM ERROR]", repr(error))
            traceback.print_exc()

        finally:
            self.shutdown()


    def shutdown(self):

        print("\n[SYSTEM] Shutting down DAZI...")

        self.running = False

        if self.voice:
            self.voice.stop()

        if self.tracker:
            try:
                self.tracker.reset()
            except Exception as error:
                print("[TRACKER ERROR]", error)

        if self.camera:
            self.camera.close()

        if self.robot:
            self.robot.close()

        cv2.destroyAllWindows()

        print("[SYSTEM] DAZI SHUTDOWN COMPLETE.")


if __name__ == "__main__":

    dazi = DaziMain()
    dazi.start()
