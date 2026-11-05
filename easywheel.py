#!/usr/bin/env python3
"""Easy Wheel: local steering experiments for Windows (Python 3.9+)."""
from __future__ import annotations
import argparse
import json
import math
import os
from pathlib import Path
import secrets
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
TOKEN = secrets.token_urlsafe(24)
TIMEOUT = 0.8

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def angle_delta(angle, center):
    return (angle - center + 180.0) % 360.0 - 180.0

def finite(value, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('Expected a finite number')
    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise ValueError('Expected a finite number') from None
    if not math.isfinite(number):
        raise ValueError('Expected a finite number')
    if not minimum <= number <= maximum:
        raise ValueError(f'Expected a number between {minimum} and {maximum}')
    return number


def valid_marker_pair(left, right, left_area, right_area):
    """Reject implausibly tiny, overlapping, or very uneven colored regions."""
    if left_area < 45 or right_area < 45:
        return False
    ratio = left_area / right_area
    distance = math.dist(left, right)
    return .2 <= ratio <= 5 and distance > max(30, .9 * math.sqrt(max(left_area, right_area)))


def analyze_camera_frame(cv2, image):
    """Find the two color markers without stretching the camera aspect ratio."""
    height, width = image.shape[:2]
    if height <= 0 or width <= 0:
        raise ValueError('Empty camera frame')
    resized_h = max(1, round(height * 480 / width))
    image = cv2.resize(image, (480, resized_h))
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    red = cv2.bitwise_or(cv2.inRange(hsv, (0, 110, 70), (10, 255, 255)),
                         cv2.inRange(hsv, (170, 110, 70), (179, 255, 255)))
    cyan = cv2.inRange(hsv, (78, 85, 70), (105, 255, 255))

    def biggest(mask):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        contour = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(contour)
        moments = cv2.moments(contour)
        if area < 45 or not moments['m00']:
            return None
        center = (int(moments['m10'] / moments['m00']), int(moments['m01'] / moments['m00']))
        return center, area

    red_marker, cyan_marker = biggest(red), biggest(cyan)
    angle = None
    if red_marker and cyan_marker and valid_marker_pair(red_marker[0], cyan_marker[0], red_marker[1], cyan_marker[1]):
        left, right = red_marker[0], cyan_marker[0]
        angle = math.degrees(math.atan2(right[1] - left[1], right[0] - left[0]))
        cv2.line(image, left, right, (235, 235, 235), 3)
        cv2.circle(image, left, 7, (255, 255, 255), 2)
        cv2.circle(image, right, 7, (255, 255, 255), 2)
    return angle, cv2.flip(image, 1)

class Wheel:
    def __init__(self):
        self.lock = threading.RLock()
        self.mode = 'keyboard'
        # Each source keeps raw angle, timestamp, and an unwrapped angle.
        self.source = {'phone': [0.0, 0.0, 0.0], 'camera': [0.0, 0.0, 0.0]}
        self.center = None
        self.steer = 0.0
        self.degrees = 50.0
        self.reverse = False
        self.phone_gas = 0.0
        self.phone_brake = 0.0
        self.frame = None
        self.camera_message = 'Camera is off'
        self.output = None
        self.output_message = 'Game output is off'
        self.running = True

    def fresh(self, mode=None):
        mode = mode or self.mode
        return (mode in self.source and self.source[mode][1] > 0 and
                0 <= time.monotonic() - self.source[mode][1] < TIMEOUT)

    def sample(self, mode, angle, gas=0.0, brake=0.0):
        with self.lock:
            now = time.monotonic()
            previous, timestamp, continuous = self.source[mode]
            valid_history = timestamp > 0 and 0 <= now - timestamp < TIMEOUT
            if valid_history:
                change = angle_delta(angle, previous)
                # Reject impossible single-frame jumps; a sustained loss times out.
                if abs(change) > 100:
                    return False
                continuous += change
            else:
                # Detect missed loss even if the next sample arrives before tick().
                if mode == self.mode:
                    if self.output is not None:
                        self.disarm('Signal lost; game output stopped. Reconnect and start it again.')
                    self.center = None
                    self.steer = 0.0
                continuous = angle
            self.source[mode] = [angle, now, continuous]
            if mode == 'phone':
                self.phone_gas, self.phone_brake = gas, brake
            if mode == self.mode and self.center is None:
                self.center = continuous
            return True

    def set_mode(self, mode):
        if mode not in ('keyboard', 'phone', 'camera'):
            raise ValueError('Unknown control mode')
        with self.lock:
            if mode != self.mode:
                self.disarm('Control mode changed; game output stopped')
                self.mode = mode
                self.center = None
                self.steer = 0.0
                # A fresh signal is needed after switching to prevent stale calibration.
                if mode in self.source:
                    self.source[mode][1] = 0.0
                self.frame = None
                self.camera_message = 'Starting camera...' if mode == 'camera' else 'Camera is off'

    def calibrate(self):
        with self.lock:
            if not self.fresh():
                raise ValueError('No live signal. Connect the phone or show both markers first.')
            self.center = self.source[self.mode][2]
            self.steer = 0.0

    def arm(self):
        with self.lock:
            if self.mode not in ('phone', 'camera') or not self.fresh():
                raise ValueError('Connect a live phone or webcam signal before starting game output.')
            if sys.platform != 'win32':
                raise ValueError('Game controller output is supported on Windows only.')
            if self.output:
                return
            try:
                import vgamepad as vg
                pad = vg.VX360Gamepad()
                pad.reset()
                pad.update()
            except Exception as exc:
                raise ValueError('Virtual controller unavailable. Run setup-gamepad.bat, accept the driver installer, then restart Easy Wheel. Details: ' + str(exc)) from exc
            self.output = pad
            self.output_message = 'Virtual Xbox controller active. F8 stops output.'

    def disarm(self, message='Game output is off'):
        with self.lock:
            pad, self.output = self.output, None
            if pad is not None:
                try:
                    pad.reset()
                    pad.update()
                except Exception:
                    pass
            self.output_message = message

    def tick(self):
        with self.lock:
            active = self.fresh() if self.mode != 'keyboard' else False
            if active and self.center is not None:
                difference = self.source[self.mode][2] - self.center
                target = clamp(difference / self.degrees, -1.0, 1.0)
                if self.reverse:
                    target = -target
                if abs(target) < .035:
                    target = 0.0
                self.steer += (target - self.steer) * .27
            else:
                self.steer = 0.0
                if self.mode in self.source:
                    self.center = None
            if self.output is not None:
                if not active:
                    self.disarm('Signal lost; game output stopped. Reconnect and start it again.')
                    return
                try:
                    # W/S remain useful with webcam mode and are mapped to Xbox triggers.
                    gas = self.phone_gas if self.mode == 'phone' else 0.0
                    brake = self.phone_brake if self.mode == 'phone' else 0.0
                    if sys.platform == 'win32':
                        import ctypes
                        keys = ctypes.windll.user32.GetAsyncKeyState
                        gas = max(gas, float(bool(keys(0x57) & 0x8000)))
                        brake = max(brake, float(bool(keys(0x53) & 0x8000)))
                    self.output.left_joystick_float(x_value_float=clamp(self.steer, -1, 1), y_value_float=0.0)
                    self.output.right_trigger_float(value_float=gas)
                    self.output.left_trigger_float(value_float=brake)
                    self.output.update()
                except Exception as exc:
                    self.disarm('Game output stopped: ' + str(exc))

    def status(self):
        with self.lock:
            live = self.fresh()
            return {'mode': self.mode, 'live': live, 'steer': round(self.steer, 4),
                    'angle': round(self.source[self.mode][2] - self.center, 1) if live and self.center is not None else 0,
                    'degrees': self.degrees, 'reverse': self.reverse,
                    'camera_message': self.camera_message, 'output': self.output is not None,
                    'output_message': self.output_message, 'windows': sys.platform == 'win32',
                    'gas': self.phone_gas if live and self.mode == 'phone' else 0,
                    'brake': self.phone_brake if live and self.mode == 'phone' else 0}

wheel = Wheel()

def control_loop():
    last_f8 = False
    try:
        while wheel.running:
            if sys.platform == 'win32':
                import ctypes
                down = bool(ctypes.windll.user32.GetAsyncKeyState(0x77) & 0x8000)
                if down and not last_f8:
                    wheel.disarm('Stopped with F8')
                last_f8 = down
            wheel.tick()
            time.sleep(1 / 30)
    except Exception as exc:
        wheel.disarm('Control loop stopped; restart Easy Wheel. Details: ' + str(exc))
        wheel.running = False
    finally:
        if wheel.output is not None:
            wheel.disarm('Easy Wheel stopped')


def camera_loop():
    """OpenCV runs outside the browser so steering still works while a game is focused."""
    cap = None
    cv2 = None
    failed = False
    while wheel.running:
        with wheel.lock:
            wanted = wheel.mode == 'camera'
        if not wanted:
            if cap is not None:
                cap.release()
                cap = None
            failed = False
            time.sleep(.1)
            continue
        if failed:
            time.sleep(.3)
            continue
        if cap is None:
            try:
                import cv2 as cv
                cv2 = cv
                backend = cv2.CAP_DSHOW if sys.platform == 'win32' else cv2.CAP_ANY
                cap = cv2.VideoCapture(0, backend)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                if not cap.isOpened():
                    cap.release()
                    cap = None
                    raise RuntimeError('Could not open webcam 0. Close other camera apps and try again.')
            except Exception as exc:
                if cap is not None:
                    cap.release()
                    cap = None
                with wheel.lock:
                    wheel.camera_message = 'Camera unavailable: ' + str(exc) + '. Install camera support if needed.'
                    wheel.frame = None
                failed = True
                continue
        try:
            ok, image = cap.read()
        except Exception as exc:
            with wheel.lock:
                wheel.camera_message = 'Camera read failed: ' + str(exc) + '. Switch modes to retry.'
                wheel.frame = None
            cap.release()
            cap = None
            failed = True
            continue
        if not ok:
            with wheel.lock:
                wheel.camera_message = 'No webcam frames. Switch modes and retry.'
                wheel.frame = None
            cap.release()
            cap = None
            failed = True
            continue
        try:
            angle, image = analyze_camera_frame(cv2, image)
            if angle is not None and wheel.sample('camera', angle):
                message = 'Both markers found'
            else:
                message = 'Show both red and cyan markers'
            good, buffer = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 72])
            with wheel.lock:
                wheel.camera_message = message
                if good:
                    wheel.frame = buffer.tobytes()
        except Exception as exc:
            with wheel.lock:
                wheel.camera_message = 'Camera processing failed: ' + str(exc) + '. Switch modes to retry.'
                wheel.frame = None
            cap.release()
            cap = None
            failed = True
            continue
        time.sleep(.04)
    if cap is not None:
        cap.release()

class Handler(BaseHTTPRequestHandler):
    server_version = 'EasyWheel/0.2'
    def log_message(self, *_):
        pass
    def send_data(self, status, data, kind='application/json; charset=utf-8'):
        if not isinstance(data, bytes):
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/api/session':
            self.send_data(200, {'token': TOKEN})
        elif path == '/api/state':
            self.send_data(200, wheel.status())
        elif path == '/api/frame':
            with wheel.lock:
                frame = wheel.frame if wheel.mode == 'camera' else None
            if frame:
                self.send_data(200, frame, 'image/jpeg')
            else:
                self.send_data(404, {'error': 'No frame'})
        else:
            files = {'/': ('index.html', 'text/html; charset=utf-8'), '/phone': ('phone.html', 'text/html; charset=utf-8'),
                     '/style.css': ('style.css', 'text/css; charset=utf-8'), '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                     '/phone.js': ('phone.js', 'text/javascript; charset=utf-8'), '/assets/marker.svg': ('assets/marker.svg', 'image/svg+xml')}
            if path not in files:
                self.send_data(404, {'error': 'Not found'})
                return
            name, kind = files[path]
            self.send_data(200, (WEB / name).read_bytes(), kind)
    def do_POST(self):
        origin = self.headers.get('Origin')
        if origin and origin not in (f'http://localhost:{self.server.server_port}', f'http://127.0.0.1:{self.server.server_port}'):
            self.send_data(403, {'error': 'Invalid origin'})
            return
        if not secrets.compare_digest(self.headers.get('X-EasyWheel-Token', ''), TOKEN):
            self.send_data(403, {'error': 'Invalid session'})
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if size < 1 or size > 2048:
                raise ValueError('Invalid request size')
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError('Expected an object')
            path = urlparse(self.path).path
            if path == '/api/phone':
                angle = finite(data.get('angle'), -180, 180)
                gas = finite(data.get('gas', 0), 0, 1)
                brake = finite(data.get('brake', 0), 0, 1)
                wheel.sample('phone', angle, gas, brake)
            elif path == '/api/mode':
                wheel.set_mode(data.get('mode'))
            elif path == '/api/settings':
                degrees = finite(data.get('degrees'), 20, 120)
                if not isinstance(data.get('reverse'), bool):
                    raise ValueError('Reverse must be true or false')
                with wheel.lock:
                    wheel.degrees = degrees
                    wheel.reverse = data['reverse']
            elif path == '/api/calibrate':
                wheel.calibrate()
            elif path == '/api/output':
                if data.get('enabled') is True:
                    wheel.arm()
                elif data.get('enabled') is False:
                    wheel.disarm()
                else:
                    raise ValueError('Invalid output state')
            else:
                self.send_data(404, {'error': 'Not found'})
                return
            self.send_data(200, {'ok': True})
        except (ValueError, TypeError, UnicodeDecodeError, OverflowError) as exc:
            self.send_data(400, {'error': str(exc)})

def main():
    parser = argparse.ArgumentParser(description='Run the local Easy Wheel app')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    except OSError as exc:
        print(f'Could not start Easy Wheel: {exc}\nClose another instance or try --port 8766.')
        return 1
    threading.Thread(target=control_loop, daemon=True).start()
    threading.Thread(target=camera_loop, daemon=True).start()
    url = f'http://localhost:{server.server_port}/'
    print('Easy Wheel is running at ' + url, flush=True)
    print('Keep this window open. Press F8 to stop game output; Ctrl+C to quit.', flush=True)
    if not args.no_browser:
        threading.Timer(.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:
        pass
    finally:
        wheel.running = False
        wheel.disarm('Easy Wheel closed')
        server.server_close()
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
