<div align="center">

# EASY WHEEL
### Turn a paper wheel into a controller.

**Your phone or webcam tracks the wheel. Easy Wheel translates the motion into steering.**

`Windows` · `Python` · `Computer vision` · `Virtual Xbox controller`

</div>

> **Status: v0.2 early prototype.** The built-in test track, phone and webcam input, and experimental virtual controller are implemented. Forza, real phone sensors, physical cameras, and the Windows driver have **not yet been tested by the author on the target devices**. Treat game compatibility and performance as unverified until you try them.

## The idea

Cut a wheel from thick cardboard, attach a phone to it, and steer by rotating it. Or attach two colored markers and let your webcam track them. Play the included test track, or send steering as an **analog Xbox left stick** to games that accept the virtual controller.

- **Phone mode:** an Android phone supplies motion data over a USB connection.
- **Webcam mode:** OpenCV tracks a red and cyan marker. Tracking runs in Python, so it can continue when the game has focus.
- **Built-in track:** a quick way to try the interface, including keyboard controls.
- **External game output:** an optional Windows virtual Xbox 360 controller, with steering on the left stick and throttle/brake on the triggers.
- **Controls:** center, sensitivity, reverse, connection status, and emergency stop.

## Before you start

You need Windows 10/11, a recent Chrome or Edge browser, and **Python 3.9 or newer**. The keyboard demo requires only Python. Phone mode currently supports **Android with USB debugging and a USB data cable**. Webcam and virtual controller support each require an optional installation explained below.

The app runs locally. It does not upload video, sensor data, or game activity. It binds its server to your own computer's loopback address. Keep the Easy Wheel terminal window open while using it.

## 1. Start Easy Wheel

1. Extract the ZIP. Open the extracted `Easy-Wheel` folder.
2. Double-click **`Start.bat`**. Keep the terminal open.
3. The dashboard should open automatically. If it doesn't, open Chrome or Edge and go to **http://localhost:8765/**.
4. Select **Keyboard** and use the left/right arrow keys or A/D to test the built-in track.

If Python is missing, install it from [python.org](https://www.python.org/downloads/windows/) and make sure the Python launcher (`py`) is installed. You can also start it from a terminal in this folder using:

```powershell
py -3 easywheel.py
```

Press **Ctrl+C** in the terminal to quit. You can close the browser after stopping the program.

## 2A. Build and connect the phone wheel

**Materials:** thick cardboard, an Android phone, a USB data cable, tape or a sturdy mount, and optionally a rubber band. Make a cardboard wheel large enough to grip; secure the phone upright in the middle with its **screen facing you** and the charging port accessible. Avoid covering the screen or power button. Make sure the phone cannot fall.

### One-time Android setup

1. On your laptop, download **SDK Platform-Tools for Windows** from the [official Android download page](https://developer.android.com/tools/releases/platform-tools). Extract its ZIP. You will get a `platform-tools` folder containing `adb.exe`.
2. On the phone, enable **Developer options** (usually tap **Build number** seven times in Settings → About phone), then turn on **USB debugging**. Exact menu names vary by phone.
3. Connect the phone to your laptop with a **data-capable USB cable**. Unlock it. If prompted, allow USB debugging for your laptop.
4. Open the `platform-tools` folder on your laptop. Click its address bar, type `cmd`, and press Enter.
5. In that Command Prompt, run:

   ```bat
   adb devices
   ```

   Your phone should appear with `device` next to it. If you see `unauthorized`, unlock the phone and accept its USB debugging prompt. If no device appears, try a data cable, a different USB port, or the phone manufacturer's USB driver.
6. Run:

   ```bat
   adb reverse tcp:8765 tcp:8765
   ```

   You may need to repeat this command after disconnecting the phone or restarting ADB.
7. Keep Easy Wheel running. On the **phone**, open Chrome and type **http://localhost:8765/phone**. This `localhost` address is forwarded to your laptop over USB. A laptop's normal Wi-Fi IP address over HTTP is not a substitute: mobile browsers restrict motion sensors on insecure origins.
8. Tap **Start sensors**, allow motion permission if requested, and select **Phone** in the laptop dashboard. Hold the wheel upright, then tap **Center wheel**. Turn it gently and check the meter. If directions are reversed, tick **Reverse steering direction** on the laptop.

Keep the phone screen on and the controller page open while using it. The page attempts to keep the screen awake, but battery settings can prevent this. The phone needs a working motion sensor. This prototype does not support iPhone USB forwarding or plug-and-play Wi-Fi; wireless pairing is a future improvement.

## 2B. Build and connect the webcam wheel

1. Double-click **`setup-camera.bat`** once. It installs `opencv-python` using pip. Internet is needed for this installation only.
2. Restart Easy Wheel, choose **Webcam**, and allow a few seconds for the camera to open. Close other apps using the camera if needed.
3. Click **Open printable markers**. Print in color, cut out the **whole strip**, and attach it horizontally across the front of your cardboard wheel facing the camera. You can also make two large red and cyan circles yourself, spaced apart.
4. Use even lighting and keep both markers visible. Hold the wheel centered, then click **Center wheel**. Turn it and check the meter. Use **Reverse steering direction** if needed.

The webcam tracker picks the largest red and cyan regions, so similar colors in the background, glare, poor light, or the marker going out of view can disrupt it. The preview is mirrored for comfort; use the direction setting to match your physical wheel. This is an experimental two-color tracker, not a full hand-tracking system.

## 3. Use with Forza-like games (experimental)

The app sends analog steering as the **left stick of a virtual Xbox 360 controller**, not as a certified steering wheel. The game must accept that virtual XInput controller; Forza-specific support has **not been verified**. The game might detect a controller differently depending on edition, settings, other controllers, launch order, and anti-cheat or input restrictions. No compatibility guarantee is made.

1. Run **`setup-gamepad.bat`** once. Read its prompt before continuing. It installs [`vgamepad`](https://github.com/yannbouteiller/vgamepad) and can open an installer for the **ViGEmBus driver**, which needs Windows permission. **ViGEmBus is retired and no longer maintained**; use it only if you accept that limitation. It is a third-party kernel driver and is not included in this project ZIP.
2. Restart Easy Wheel. Connect and calibrate Phone or Webcam. Confirm the dashboard meter follows your wheel and reverse it if necessary.
3. Click **Enable game output** and confirm. This creates a virtual Xbox-style controller. The app keeps sending input while you are in another window, so leave the terminal running.
4. With Phone mode, hold the **Accelerate** and **Brake** buttons on the phone screen to control the virtual triggers. Alternatively, on Windows, holding **W** or **S** also maps to the virtual right or left trigger in either mode. You may need to check your game's controls or remap them. For webcam mode, W/S are the included way to drive; Easy Wheel does not provide separate physical pedals.
5. Open your game and check its controller settings. Try a free-drive or offline area first. You may need to disconnect other controllers or restart the game after enabling output. Test steering, accelerator, and brake before driving normally.
6. To stop: press **F8** anywhere on Windows, or click **Stop game output** on the dashboard. The virtual controller is reset when output stops or its tracking signal is lost. You must enable it again after a signal loss.

Game output is system-wide while active; another application that reads gamepads may also receive it. W/S trigger mapping is global while output is active. F8 is best-effort and only works while the Easy Wheel process is running. Do not rely on this prototype where an unintended input could cause harm. Closing a game doesn't automatically disable output.

### Game not responding?

- Check that the wheel meter moves **before** enabling output and stays live after switching to the game.
- Make sure `setup-gamepad.bat` completed and the driver installation was accepted. Restart Easy Wheel, enable output, and then restart the game.
- In Windows, search for **Set up USB game controllers** (`joy.cpl`) and check whether the virtual controller appears. A controller may need a game or tester that understands XInput.
- In the game, select its controller input and check steering and trigger mappings. The output is a controller, not a steering-wheel device.
- Some games may reject or handle virtual devices differently. Forza compatibility remains a test to perform, not a verified claim.

## Troubleshooting

| Symptom | Try this |
|---|---|
| Dashboard won't open | Keep the terminal open and visit `http://localhost:8765/`. Check that Python is installed and another copy isn't using port 8765. |
| Phone page won't load | Check `adb devices`, approve USB debugging, run `adb reverse tcp:8765 tcp:8765`, and use the exact `localhost` address **on the phone**. |
| No phone motion | Use Chrome on Android, tap Start sensors, allow permissions, keep the screen on, and hold the phone upright rather than flat. Some devices/browsers do not expose usable sensors. |
| Webcam is blank | Run `setup-camera.bat`, restart, close other camera apps, and check Windows camera privacy settings. Switch away and back to Webcam to retry. |
| Webcam tracking jumps | Make the two circles larger, improve lighting, and remove similarly colored background objects. |
| Turns the wrong way | Check **Reverse steering direction** and calibrate again. |
| Output stopped | A signal may have been lost. Reconnect, calibrate, then explicitly enable game output again. |
| `py` is not recognized | Reinstall Python with the Python launcher enabled; the `Start.bat` launcher also tries `python`. |

## How it works

```text
Phone accelerometer  ──USB / localhost──┐
                                       ├── angle → calibration → smoothing → virtual Xbox stick
Webcam + colored markers ──OpenCV───────┘                            └──────→ built-in track
```

The phone page computes a tilt angle from the gravity vector; the webcam computes the angle between the largest red and cyan regions. The Python server applies calibration, a dead zone, scaling, and smoothing. A sensor timeout automatically resets and disables external output. A newly restored signal is centered again; calibrate before re-enabling game output. The phone sends data to a local HTTP endpoint with a per-session token; no cloud service is involved.

The controller signal is not the same as force-feedback steering and does not make the paper wheel a physical USB racing wheel. There is no force feedback, wheel rotation limit, steering-wheel axis, or game-specific integration in this version.

## Project files

```text
Easy-Wheel/
├── easywheel.py           Local server, tracker, and gamepad bridge
├── Start.bat              Windows launcher
├── setup-camera.bat       Optional OpenCV installation
├── setup-gamepad.bat      Optional virtual gamepad installation
├── web/                   Dashboard, phone page, track, and markers
└── tests/                 Tests for controller logic and local API
```

Run the tests with `py -3 -m unittest discover -s tests -v`. Python is enough for the core tests; no webcam, phone, or virtual driver is required. The optional image simulation is skipped if Pillow, NumPy, and SciPy are unavailable, and the real-OpenCV synthetic image test is skipped if OpenCV/NumPy are unavailable. If you have Node.js, `node tests/test_phone_integration.js` and `node tests/test_dashboard_integration.js` run additional simulations against the local Python server.

See [CALCULATIONS.md](CALCULATIONS.md) for the steering math and [TESTING.md](TESTING.md) for exactly what was tested and what still needs real hardware.

## Roadmap

- Test on actual Android phones, webcams, Windows PCs, and specific games; document confirmed results.
- Simplify phone pairing and explore wireless connections without weakening browser security.
- Improve marker robustness and add camera selection.
- Add better pedal options, controller diagnostics, and saved profiles.
- Consider active alternatives to the retired virtual controller driver.

## License

MIT. See [LICENSE](LICENSE). Third-party dependencies and drivers have their own licenses.


-Made With The Help Of AI 
- Namit Chougale
