
import time

from robot.servo import DaziServoController


robot = DaziServoController()

try:

    print("Testing DAZI servo...")

    robot.move("eye_horizontal", 110)
    time.sleep(2)

    robot.move("eye_horizontal", 90)
    time.sleep(2)

    robot.move("eye_vertical", 110)
    time.sleep(2)

    robot.move("eye_vertical", 90)
    time.sleep(2)

    robot.move("neck_horizontal", 110)
    time.sleep(2)

    robot.move("neck_horizontal", 90)
    time.sleep(2)

    robot.move("mouth", 45)
    time.sleep(2)

    robot.move("mouth", 90)

    print("Servo test completed")

finally:
    robot.close()
