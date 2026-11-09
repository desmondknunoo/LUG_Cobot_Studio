"""Example 1 - wave and LED (Python version of example_1_wave_and_led.json).

Zero pose, waves joint 1 three times with green / red LED, waves joint 6 once,
then ends in the AiKit observe pose. Nothing should be under or near the arm.

Stop Studio first (it holds the serial port), then:

    py -3.13 examples/example_python/example_1_wave_and_led.py
    py -3.13 examples/example_python/example_1_wave_and_led.py --port SIMULATED   # dry run
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(__doc__, camera=False)

print("hello from myCobot - safe motion test, nothing under the arm please")
mc.set_color(0, 0, 255)
mc.sync_send_angles([0, 0, 0, 0, 0, 0], 40)        # zero pose
sleep(1)

for _ in range(3):
    mc.set_color(0, 255, 0)
    mc.jog_increment(1, 20, 40)                    # joint 1 +20 deg
    sleep(0.5)
    mc.set_color(255, 0, 0)
    mc.jog_increment(1, -20, 40)                   # joint 1 back
    sleep(0.5)

mc.jog_increment(6, 30, 40)                        # twist the wrist
sleep(0.5)
mc.jog_increment(6, -30, 40)

mc.set_color(0, 0, 255)
mc.sync_send_angles(HOME_POSE, 40)                 # AiKit observe pose
print("done - the arm is in the AiKit observe pose")
