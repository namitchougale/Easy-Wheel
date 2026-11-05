# Easy Wheel — testing record

## v0.2 checks in the development environment

- **Python:** 27 tests discovered; 26 passed and one real-OpenCV test was skipped because OpenCV was not installed in the environment.
- **Steering math:** 5,000 deterministic angle-wrap cases; full rotations in both directions; calibration, scaling, saturation, dead zone, smoothing, inversion, and rejected sensor spikes.
- **Signal safety:** simulated timeout, signal return between processing ticks, mode changes, pedal values, controller reset, a camera-read exception, and an unexpected control-loop failure.
- **Camera calculations:** synthetic contour geometry for 36 angle/resolution combinations and synthetic red/cyan marker images at eight angles and two simulated brightness levels. The latter used a Pillow/NumPy/SciPy approximation of the required image operations, not OpenCV.
- **Phone integration:** ran the actual phone-page JavaScript with simulated browser/sensor events against the real local Python server. Checked 0°/30° readings, gas/brake press and release, stale data, and timeout.
- **Dashboard integration:** ran the actual dashboard JavaScript with a simulated DOM against the real local Python server. Checked startup, mode changes, status, settings, calibration, pause, and reset.
- **Local API:** checked authentication token handling, accepted and rejected origins, invalid values, malformed data, and static-file routing.
- **Windows controller logic:** used a fake gamepad in tests to exercise axis, trigger, and reset calls. It did not load the Windows driver.

## Not tested in this environment

A Windows installation, Windows `.bat` files, the actual ViGEmBus driver, the native virtual controller, real OpenCV, a real webcam, a physical Android phone/ADB setup, actual browser rendering or input events, and real games including Forza and SuperTuxKart. These require the target devices or dependencies. Passing simulated tests does **not** establish game compatibility, hardware safety, real-world latency, or that the software has no other bugs.

## Run checks

From the extracted project folder:

```bat
py -3 -m unittest discover -s tests -v
node tests/test_phone_integration.js
node tests/test_dashboard_integration.js
```

The Node commands require Node.js and are optional. The core Python suite skips tests when optional image libraries are missing. Installing OpenCV enables the real-OpenCV synthetic image test; the separate pixel simulation needs Pillow, NumPy, and SciPy. The tests do not require a game, webcam, phone, or virtual controller and do not validate those devices.
