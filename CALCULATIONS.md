# Easy Wheel — steering calculations

This describes the v0.2 prototype. Angles below are degrees unless noted. The test suite includes numeric examples, boundary cases, and synthetic camera images. It is not a calibration certificate or proof of compatibility with physical hardware.

## Phone angle

With the phone upright and its screen facing the driver, the phone page reads the x and y components of acceleration including gravity and calculates:

```text
angle = atan2(x, y) × 180 / π
```

For example, if `x = 4.905` and `y ≈ 8.496`, the calculated angle is approximately **30°**. When the in-plane gravity magnitude `sqrt(x² + y²)` is below `2 m/s²`, the phone is too flat or the signal is unsuitable; the reading is not sent. Movement, vibration, device orientation, different hardware, and browser behavior can affect the result. This is not a gyroscope-based steering angle or a fusion algorithm.

## Webcam angle

The camera image is resized to a width of 480 pixels without intentionally stretching its original aspect ratio. The tracker selects the largest red and cyan regions, measures their centers, and uses:

```text
angle = atan2(cyan_y − red_y, cyan_x − red_x) × 180 / π
```

A line running 400 pixels right and 300 pixels down produces `atan2(300, 400) ≈ 36.87°`. The tracker rejects tiny regions, very unequal marker sizes, and markers too close together. Similar red/cyan objects, lighting, motion blur, glare, blocked markers, and the webcam's lens can still produce errors. Marker detection is a color heuristic, not a guarantee that the right objects were found.

## Angle wrapping and centering

Sensors report angles between −180° and 180°. For each new reading, the smallest incremental change is:

```text
step = ((new_raw − previous_raw + 180) mod 360) − 180
continuous_angle += step
wheel_angle = continuous_angle − calibrated_center
```

This avoids a sudden left/right reversal at the ±180° reporting boundary when readings arrive often enough. Changes greater than 100° in a single accepted sample are ignored as likely glitches. This cannot distinguish every possible fast or incorrect movement, and more than 180° of actual movement between two readings is inherently ambiguous.

The first accepted signal establishes a center; **Center wheel** sets a new one. When the signal has been lost, the next accepted sample establishes a new center and game output remains disabled until the user enables it again.

## Steering output

```text
target = clamp(wheel_angle / full_turn_angle, −1, +1)
if reverse: target = −target
if |target| < 0.035: target = 0
smoothed = previous + 0.27 × (target − previous)
```

For a full-turn setting of 50°, a 25° turn produces a target of `0.5`. From rest, the first smoothed value is `0.135`; repeated updates approach `0.5`. A 1° turn corresponds to `0.02`, inside the dead zone, and produces zero target. A 75° turn saturates at `1.0`. Reverse changes the sign.

The server aims to update 30 times per second, but actual timing varies with system load. The optional virtual controller maps `−1..+1` to the Xbox left stick's horizontal axis. Accelerator and brake are values from `0..1` sent to the right and left triggers.

## Signal loss

The server considers a reading stale after **0.8 seconds** without a newly accepted sample. The processing loop then zeros steering, resets the virtual pad, and disables output. A gap is also detected if a new sample arrives after a timeout but before the next processing tick. On a nonresponsive or overloaded OS, actual stopping time can be longer; the emergency stop is not a hardware safety device.

The phone page does not repeatedly resend an unchanged motion event. Button changes may send once while the latest motion reading is recent so release events can propagate. A suspended phone page, locked screen, sensor failure, or cable removal eventually causes a timeout. Reconnection does not automatically turn game output back on.
