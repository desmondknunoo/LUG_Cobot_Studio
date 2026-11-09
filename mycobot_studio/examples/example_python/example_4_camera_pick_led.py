"""Example 4 - camera pick + LED (Python version of example_4_camera_pick_led.json).

Observe pose, one colour-recognition pick with the AiKit camera, then the LED lights in
the colour of the cube that was picked (red / green / blue / yellow / cyan). Needs the
AiKit board with its two ArUco markers under the camera and one coloured cube on it.

Stop Studio first (it holds the serial port and the camera), then:

    py -3.13 examples/example_python/example_4_camera_pick_led.py
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(__doc__)

LED = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255),
       "yellow": (255, 255, 0), "cyan": (0, 255, 255)}

print("pick one coloured cube and light the LED in its colour")
mc.sync_send_angles(HOME_POSE, 40)                 # observe pose: arm out of the camera's view

vision.pick("color")                               # calibrate -> detect -> pick -> drop in its bin
label = vision.last_label()
print("picked:", label)

if label in LED:
    mc.set_color(*LED[label])
sleep(2)
mc.set_color(255, 255, 255)

vision.stop()
print("done")
