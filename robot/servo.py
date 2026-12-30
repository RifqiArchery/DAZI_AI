
import time
import serial
import threading

from core.config import config


class DaziServoController:

    SERVO_COMMANDS = {
        "mouth": "M",
        "eye_horizontal": "EX",
        "eye_vertical": "EY",
        "neck_horizontal": "NX",
        "neck_vertical": "NY"
    }

    def __init__(self):
        settings = config.get("robot") or {}

        self.enabled = settings.get("enabled", True)
        self.port = settings.get("port", "COM5")
        self.baudrate = settings.get("baudrate", 115200)
        self.serial_lock = threading.Lock()
        self.serial_buffer = ""

        self.connection = None
        self.last_angles = {}

        if not self.enabled:
            print("[ROBOT] Controller disabled in config.json. Running in vision/voice-only mode.")
            return

        self.connect()

    def connect(self):
        try:
            self.connection = serial.Serial(
                self.port,
                self.baudrate,
                timeout=1,
                write_timeout=1
            )

            # ESP32 biasanya restart saat Serial dibuka
            time.sleep(2)
            self.connection.reset_input_buffer()

            print(
                f"[ROBOT] ESP32 connected: "
                f"{self.port} @ {self.baudrate}"
            )

        except serial.SerialException as error:
            self.connection = None
            raise RuntimeError(
                f"[ROBOT ERROR] Serial connection failed: {error}"
            )

    def _prepare_angle(self, servo_name, angle):
        servo_config = config.get("servos", servo_name)

        if not servo_config:
            raise ValueError(
                f"Missing configuration for {servo_name}"
            )

        if not servo_config.get("enabled", True):
            return None

        minimum = servo_config["min_angle"]
        maximum = servo_config["max_angle"]

        return max(minimum, min(maximum, int(round(angle))))

    def _send(self, servo_name, angle):
        if not self.enabled:
            return False

        if not self.connection or not self.connection.is_open:
            raise RuntimeError("[ROBOT ERROR] ESP32 is disconnected")

        command = self.SERVO_COMMANDS[servo_name]
        message = f"{command},{angle}\n"

        with self.serial_lock:
            self.connection.write(message.encode("utf-8"))

        self.last_angles[servo_name] = angle
    

    def move(self, servo_name, angle):
        if not self.enabled:
            return False

        if servo_name not in self.SERVO_COMMANDS:
            raise ValueError(f"Unknown servo: {servo_name}")

        angle = self._prepare_angle(servo_name, angle)

        if angle is None:
            return False

        self._send(servo_name, angle)

        print(f"[SERVO] {servo_name} = {angle}°")

        return True

    
    def move_tracking(self, eye_h, eye_v, neck_h, neck_v):
        if not self.enabled:
            return False

        values = {
            "eye_horizontal": eye_h,
            "eye_vertical": eye_v,
            "neck_horizontal": neck_h,
            "neck_vertical": neck_v
        }

        prepared = {}

        for name, angle in values.items():
            prepared[name] = self._prepare_angle(name, angle)

        for name, angle in prepared.items():
            if angle is None:
                continue

            if self.last_angles.get(name) != angle:
                self._send(name, angle)

        eye_h = prepared["eye_horizontal"]
        eye_v = prepared["eye_vertical"]
        neck_h = prepared["neck_horizontal"]
        neck_v = prepared["neck_vertical"]

        print(
            f"[SERVO] Eye=({eye_h},{eye_v}) "
            f"| Neck=({neck_h},{neck_v})"
        )


    def move_all(self, angle=90):
        for servo_name in self.SERVO_COMMANDS:
            self.move(servo_name, angle)
    
    def read_response(self):
        if not self.enabled or not self.connection or not self.connection.is_open:
            return None

        try:
            with self.serial_lock:
                waiting = self.connection.in_waiting

                if waiting <= 0:
                    return None

                data = self.connection.read(waiting)

            self.serial_buffer += data.decode(
                "utf-8", errors="replace"
            )

            while "\n" in self.serial_buffer:
                response, self.serial_buffer = (
                    self.serial_buffer.split("\n", 1)
                )

                response = response.strip()

                if response:
                    print(f"[ESP32] {response}")

        except serial.SerialException as error:
            print("[SERIAL ERROR]", error)

    def close(self):
        if self.connection and self.connection.is_open:
            self.connection.close()
            print("[ROBOT] Serial disconnected")
        elif not self.enabled:
            print("[ROBOT] Controller was disabled; no serial connection to close.")
        else:
            print("[ROBOT] Serial disconnected")
