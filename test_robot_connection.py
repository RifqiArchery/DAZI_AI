
import time

from robot.servo import DaziServoController

robot = DaziServoController()

try:
    print("\n=== DAZI ROBOT CONNECTION TEST ===")

    robot.move("eye_horizontal", 95)
    time.sleep(0.5)
    robot.read_response()

    robot.move("eye_vertical", 95)
    time.sleep(0.5)
    robot.read_response()

    robot.move("neck_horizontal", 95)
    time.sleep(0.5)
    robot.read_response()

    robot.move("neck_vertical", 95)
    time.sleep(0.5)
    robot.read_response()

    robot.move("mouth", 95)
    time.sleep(0.5)
    robot.read_response()

    print("\n=== TEST FINISHED ===")

finally:
    robot.close()
