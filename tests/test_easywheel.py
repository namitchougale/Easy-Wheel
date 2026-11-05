import http.client
import ctypes
import sys
import types
import importlib.util
import json
import math
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('easywheel', Path(__file__).resolve().parents[1] / 'easywheel.py')
ew = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ew)

class FakePad:
    def __init__(self):
        self.reset_count = 0
        self.updates = 0
        self.axis = None
        self.gas = None
        self.brake = None
    def reset(self): self.reset_count += 1
    def update(self): self.updates += 1
    def left_joystick_float(self, x_value_float, y_value_float): self.axis = x_value_float
    def right_trigger_float(self, value_float): self.gas = value_float
    def left_trigger_float(self, value_float): self.brake = value_float

class SteeringTests(unittest.TestCase):
    def test_wraparound(self):
        self.assertEqual(ew.angle_delta(-175, 175), 10)
        self.assertEqual(ew.angle_delta(175, -175), -10)
    def test_calibrate_scale_reverse_and_deadzone(self):
        w = ew.Wheel(); w.set_mode('phone'); w.sample('phone', 170)
        w.sample('phone', -140)
        for _ in range(50): w.tick()
        self.assertAlmostEqual(w.steer, 1.0, places=4)
        w.reverse = True
        for _ in range(50): w.tick()
        self.assertAlmostEqual(w.steer, -1.0, places=4)
        w.calibrate()
        for _ in range(20): w.tick()
        self.assertAlmostEqual(w.steer, 0, places=4)
    def test_signal_loss_neutralizes_virtual_pad_and_requires_reenable(self):
        w = ew.Wheel(); w.set_mode('phone'); w.sample('phone', 0, 1, 0)
        pad=FakePad(); w.output=pad
        w.sample('phone', 35, 1, 0); w.tick()
        self.assertGreater(pad.axis, 0); self.assertEqual(pad.gas, 1)
        w.source['phone'][1] = time.monotonic() - ew.TIMEOUT - 1
        w.tick()
        self.assertIsNone(w.output); self.assertEqual(pad.reset_count, 1); self.assertEqual(w.steer, 0)
        w.sample('phone', 20, 1, 0); w.tick()
        self.assertIsNone(w.output)
    def test_mode_change_resets_output(self):
        w=ew.Wheel(); w.set_mode('phone');w.sample('phone', 0);pad=FakePad();w.output=pad
        w.set_mode('camera');self.assertIsNone(w.output);self.assertEqual(pad.reset_count,1)
        self.assertIsNone(w.center);self.assertFalse(w.fresh())
    def test_windows_virtual_controller_flow_with_mock_driver(self):
        w = ew.Wheel(); w.set_mode('phone'); w.sample('phone', 0)
        fake_pad = FakePad()
        fake_driver = types.SimpleNamespace(VX360Gamepad=lambda: fake_pad)
        fake_windows = types.SimpleNamespace(user32=types.SimpleNamespace(GetAsyncKeyState=lambda _: 0))
        with patch.object(sys, 'platform', 'win32'), patch.dict(sys.modules, {'vgamepad':fake_driver}), patch.object(ctypes, 'windll', fake_windows, create=True):
            w.arm()
            self.assertIs(w.output, fake_pad)
            w.sample('phone', 25, 1, 0)
            w.tick()
            self.assertGreater(fake_pad.axis, 0)
            self.assertEqual(fake_pad.gas, 1)
            w.disarm()
            self.assertIsNone(w.output)
            self.assertEqual(fake_pad.reset_count, 2)

    def test_control_loop_unexpected_error_resets_controller(self):
        w=ew.Wheel(); pad=FakePad();w.output=pad
        with patch.object(ew,'wheel',w),patch.object(w,'tick',side_effect=RuntimeError('simulated failure')):
            ew.control_loop()
        self.assertFalse(w.running);self.assertIsNone(w.output)
        self.assertEqual(pad.reset_count,1);self.assertIn('restart Easy Wheel',w.output_message)

    def test_emergency_f8_resets_active_controller(self):
        w=ew.Wheel();w.set_mode('phone');w.sample('phone',0);pad=FakePad();w.output=pad
        fake_windows=types.SimpleNamespace(user32=types.SimpleNamespace(GetAsyncKeyState=lambda _: 0x8000))
        def stop_loop(_): w.running=False
        with patch.object(ew,'wheel',w),patch.object(sys,'platform','win32'),patch.object(ctypes,'windll',fake_windows,create=True),patch.object(ew.time,'sleep',side_effect=stop_loop):
            ew.control_loop()
        self.assertIsNone(w.output);self.assertEqual(pad.reset_count,1)
        self.assertEqual(w.output_message,'Stopped with F8')

    def test_camera_read_failure_releases_camera_and_preserves_error(self):
        class FakeCapture:
            released=False; reads=0
            def set(self,*_): pass
            def isOpened(self): return True
            def read(self):
                self.reads+=1
                if self.reads==1:return True,object()
                raise RuntimeError('simulated camera read failure')
            def release(self): self.released=True
        class Encoded:
            def tobytes(self):return b'jpeg-test'
        capture=FakeCapture()
        cv=types.SimpleNamespace(CAP_ANY=0,CAP_DSHOW=0,CAP_PROP_FRAME_WIDTH=1,CAP_PROP_FRAME_HEIGHT=2,
                                 IMWRITE_JPEG_QUALITY=3,VideoCapture=lambda *_:capture,
                                 imencode=lambda *_:(True,Encoded()))
        w=ew.Wheel();w.set_mode('camera')
        with patch.object(ew,'wheel',w),patch.dict(sys.modules,{'cv2':cv}),patch.object(ew,'analyze_camera_frame',return_value=(30,object())):
            thread=threading.Thread(target=ew.camera_loop);thread.start()
            deadline=time.monotonic()+2
            while 'Camera read failed' not in w.camera_message and time.monotonic()<deadline:
                time.sleep(.02)
            w.running=False;thread.join(timeout=1)
        self.assertFalse(thread.is_alive());self.assertTrue(capture.released)
        self.assertIn('Camera read failed',w.camera_message);self.assertIsNone(w.frame)

    def test_phone_values_must_be_finite(self):
        for value in (float('nan'),float('inf'),True,'1',None):
            with self.assertRaises(ValueError): ew.finite(value,0,1)

class LocalApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_wheel=ew.wheel; ew.wheel=ew.Wheel()
        cls.server=ew.ThreadingHTTPServer(('127.0.0.1',0),ew.Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
        cls.port=cls.server.server_port
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join();ew.wheel=cls.old_wheel
    def request(self,method,path,body=None,token=None,origin=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=2)
        headers={}
        if body is not None:
            body=json.dumps(body);headers['Content-Type']='application/json'
        if token is not None:headers['X-EasyWheel-Token']=token
        if origin:headers['Origin']=origin
        conn.request(method,path,body=body,headers=headers)
        res=conn.getresponse();data=res.read();conn.close()
        return res.status,data
    def test_dashboard_phone_and_marker_are_served(self):
        for path,needle in [('/',b'EASY'),('/phone',b'LET'),('/assets/marker.svg',b'<svg')]:
            status,data=self.request('GET',path);self.assertEqual(status,200);self.assertIn(needle,data)
        self.assertEqual(self.request('GET','/../easywheel.py')[0],404)
    def test_api_rejects_invalid_data_without_changing_settings(self):
        _,data=self.request('GET','/api/session');token=json.loads(data)['token']
        self.assertEqual(self.request('POST','/api/mode',{'mode':'phone'},token)[0],200)
        self.assertEqual(self.request('POST','/api/settings',{'degrees':50,'reverse':False},token)[0],200)
        for settings in ({'degrees':19,'reverse':False},{'degrees':121,'reverse':False},{'degrees':80,'reverse':'yes'},{'degrees':float('nan'),'reverse':False}):
            self.assertEqual(self.request('POST','/api/settings',settings,token)[0],400)
            _,state=self.request('GET','/api/state');values=json.loads(state)
            self.assertEqual(values['degrees'],50);self.assertIs(values['reverse'],False)
        for sample in ({'angle':181}, {'angle':-181}, {'angle':0,'gas':2}, {'angle':0,'brake':-1}, {'angle':True}, {'angle':float('inf')}):
            self.assertEqual(self.request('POST','/api/phone',sample,token)[0],400)
    def test_malformed_bytes_and_unapproved_origins_fail(self):
        _,data=self.request('GET','/api/session');token=json.loads(data)['token']
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=2)
        conn.request('POST','/api/phone',body=b'\xff',headers={'X-EasyWheel-Token':token,'Content-Type':'application/json'})
        res=conn.getresponse();res.read();self.assertEqual(res.status,400);conn.close()
        self.assertEqual(self.request('POST','/api/mode',{'mode':'phone'},token,'http://localhost:1')[0],403)
        self.assertEqual(self.request('POST','/api/mode',{'mode':'invalid'},token)[0],400)
        self.assertEqual(self.request('POST','/not-an-api',{},token)[0],404)

    def test_phone_connection_and_origin_protection(self):
        status,data=self.request('GET','/api/session');self.assertEqual(status,200)
        token=json.loads(data)['token']
        self.assertEqual(self.request('POST','/api/phone',{'angle':1})[0],403)
        self.assertEqual(self.request('POST','/api/phone',{'angle':1},token,'https://evil.example')[0],403)
        self.assertEqual(self.request('POST','/api/mode',{'mode':'phone'},token)[0],200)
        self.assertEqual(self.request('POST','/api/phone',{'angle':12,'gas':1,'brake':0},token)[0],200)
        status,data=self.request('GET','/api/state');s=json.loads(data)
        self.assertTrue(s['live']);self.assertEqual(s['gas'],1)
        self.assertEqual(self.request('POST','/api/calibrate',{},token)[0],200)
        self.assertEqual(self.request('POST','/api/phone',{'angle':'bad'},token)[0],400)

if __name__=='__main__': unittest.main()
