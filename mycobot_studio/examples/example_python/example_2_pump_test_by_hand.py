"""Example 2 - pump test by hand (Python version of example_2_pump_test_by_hand.json).

No arm motion. LED yellow for 3 s (get ready), green = pump on for 5 s (hold a cube to the
suction cup, then let go: it should stay), red = pump off (the cube drops), blue = done.

Stop Studio first (it holds the serial port), then:

    py -3.13 examples/example_python/example_2_pump_test_by_hand.py
    py -3.13 examples/example_python/example_2_pump_test_by_hand.py --port SIMULATED   # dry run
"""
from studio import connect, sleep

mc, vision, HOME_POSE, args = connect(__doc__, camera=False)

print("pump test: hold a cube against the suction cup when the LED turns green")
mc.set_color(255, 255, 0)
sleep(3)

mc.set_color(0, 255, 0)
mc.pump_on()
print("pump ON - let go of the cube, it should stay")
sleep(5)

mc.set_color(255, 0, 0)
mc.pump_off()
print("pump OFF - the cube drops")
sleep(1)

mc.set_color(0, 0, 255)
print("done")
