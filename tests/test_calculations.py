"""Deterministic safety, angle, and camera geometry tests. No hardware needed."""
import importlib.util
import math
from pathlib import Path
import random
import time
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('easywheel_calcs', Path(__file__).resolve().parents[1] / 'easywheel.py')
ew = importlib.util.module_from_spec(spec); spec.loader.exec_module(ew)

class Pad:
    def __init__(self): self.reset_count = 0; self.values = []
    def reset(self): self.reset_count += 1
    def update(self): pass
    def left_joystick_float(self, x_value_float, y_value_float): self.values.append(x_value_float)
    def right_trigger_float(self, value_float): self.gas = value_float
    def left_trigger_float(self, value_float): self.brake = value_float

class AngleCalculations(unittest.TestCase):
    def test_angle_delta_properties_over_many_turns(self):
        rng = random.Random(29)
        for _ in range(5000):
            a, b = rng.uniform(-10000, 10000), rng.uniform(-10000, 10000)
            delta=ew.angle_delta(a,b)
            self.assertGreaterEqual(delta, -180); self.assertLess(delta, 180)
            self.assertAlmostEqual(ew.angle_delta(a+360*7,b-360*3),delta,places=8)
    def test_full_rotation_does_not_flip_steering(self):
        w=ew.Wheel();w.set_mode('phone');w.sample('phone',0)
        for a in [45,90,135,179,-170,-130,-90,-45,0]:
            self.assertTrue(w.sample('phone',a));w.tick()
            self.assertGreaterEqual(w.steer,0)
        self.assertAlmostEqual(w.status()['angle'],360,places=2)
    def test_reverse_rotation_does_not_flip_steering(self):
        w=ew.Wheel();w.set_mode('phone');w.sample('phone',0)
        for a in [-45,-90,-135,-179,170,130,90,45,0]:
            self.assertTrue(w.sample('phone',a));w.tick()
            self.assertLessEqual(w.steer,0)
        self.assertAlmostEqual(w.status()['angle'],-360,places=2)
    def test_scale_clamp_deadzone_smoothing_and_reverse(self):
        w=ew.Wheel();w.set_mode('phone');w.sample('phone',0)
        w.sample('phone',25);w.tick();self.assertAlmostEqual(w.steer,.135)
        for _ in range(100): w.tick()
        self.assertAlmostEqual(w.steer,.5,places=8)
        w.reverse=True
        for _ in range(100): w.tick()
        self.assertAlmostEqual(w.steer,-.5,places=8)
        w.reverse=False; w.sample('phone',75)
        for _ in range(100):w.tick()
        self.assertAlmostEqual(w.steer,1,places=8)
        w.calibrate(); w.sample('phone',76)
        for _ in range(100):w.tick()
        self.assertAlmostEqual(w.steer,0,places=8)
    def test_calibration_wraps_center_and_restarts(self):
        w=ew.Wheel();w.set_mode('phone');w.sample('phone',170);w.sample('phone',-170)
        self.assertEqual(w.status()['angle'],20)
        w.calibrate();w.sample('phone',-165)
        self.assertEqual(w.status()['angle'],5)
    def test_spurious_angular_jump_is_not_accepted(self):
        clock=[10.0]
        with patch.object(ew.time,'monotonic',side_effect=lambda:clock[0]):
            w=ew.Wheel();w.set_mode('phone');w.sample('phone',0)
            clock[0]+=.05
            self.assertFalse(w.sample('phone',160,1,0))
            self.assertEqual(w.source['phone'][0],0)
            self.assertEqual(w.phone_gas,0)
            self.assertTrue(w.sample('phone',20,.5,0))
            self.assertEqual(w.phone_gas,.5)
    def test_disconnect_and_reconnect_between_ticks_still_disarms(self):
        clock=[10.0]
        with patch.object(ew.time,'monotonic',side_effect=lambda:clock[0]):
            w=ew.Wheel();w.set_mode('phone');w.sample('phone',0,1,0)
            pad=Pad();w.output=pad
            clock[0]+=ew.TIMEOUT+.1
            w.sample('phone',60,0,0)
            self.assertIsNone(w.output);self.assertEqual(pad.reset_count,1)
            self.assertEqual(w.steer,0);self.assertEqual(w.status()['angle'],0)
            self.assertIn('Signal lost', w.output_message)
    def test_timeout_zeroes_and_new_sample_recenters(self):
        clock=[10.0]
        with patch.object(ew.time,'monotonic',side_effect=lambda:clock[0]):
            w=ew.Wheel();w.set_mode('phone');w.sample('phone',0);w.sample('phone',30);w.tick()
            clock[0]+=ew.TIMEOUT+.1;w.tick();self.assertEqual(w.steer,0);self.assertIsNone(w.center)
            w.sample('phone',60);self.assertEqual(w.status()['angle'],0)
    def test_bad_values_and_boundary(self):
        for n in [True, None, '1', float('nan'),float('inf'), 10**1000, -181, 181]:
            with self.subTest(value=str(n)[:50]):
                with self.assertRaises(ValueError):ew.finite(n,-180,180)
        self.assertEqual(ew.finite(-180,-180,180),-180)
        self.assertEqual(ew.finite(180,-180,180),180)
    def test_marker_pair_size_and_distance_limits(self):
        self.assertTrue(ew.valid_marker_pair((0,0),(100,0),100,100))
        self.assertFalse(ew.valid_marker_pair((0,0),(100,0),10,100))
        self.assertFalse(ew.valid_marker_pair((0,0),(1,0),100,100))
        self.assertFalse(ew.valid_marker_pair((0,0),(100,0),10000,100))

class FakeImage:
    def __init__(self,width,height,red,cyan,red_area=1000,cyan_area=1000):
        self.shape=(height,width,3);self.red=red;self.cyan=cyan
        self.red_area=red_area;self.cyan_area=cyan_area
class FakeCV:
    COLOR_BGR2HSV=1;RETR_EXTERNAL=1;CHAIN_APPROX_SIMPLE=1
    def resize(self,image,size):
        w,h=size;oldh,oldw=image.shape[:2];sx=w/oldw;sy=h/oldh
        self.last_resize=(sx,sy)
        p=lambda v: None if v is None else (v[0]*sx,v[1]*sy)
        return FakeImage(w,h,p(image.red),p(image.cyan),image.red_area*sx*sy,image.cyan_area*sx*sy)
    def cvtColor(self,image,_):return image
    def inRange(self,image,low,high):
        if low[0]==0:return [] if image.red is None else [(image.red,image.red_area)]
        if low[0]==170:return []
        return [] if image.cyan is None else [(image.cyan,image.cyan_area)]
    def bitwise_or(self,a,b):return a+b
    def findContours(self,mask,*args):return mask,None
    def contourArea(self,contour):return contour[1]
    def moments(self,contour):
        (x,y),area=contour;return {'m00':area,'m10':x*area,'m01':y*area}
    def line(self,*args):pass
    def circle(self,*args):pass
    def flip(self,image,_):return image

class VisionGeometryTests(unittest.TestCase):
    def test_synthetic_markers_at_multiple_angles_and_resolutions(self):
        for width,height in [(640,480),(1280,720),(720,1280)]:
            for target in [-150,-120,-90,-45,-15,0,15,45,90,120,150,180]:
                # Adapter supplies synthetic marker contours; it is not OpenCV.
                center=(width/2,height/2);r=250
                other=(center[0]+r*math.cos(math.radians(target)),center[1]+r*math.sin(math.radians(target)))
                cv=FakeCV();angle,im=ew.analyze_camera_frame(cv,FakeImage(width,height,center,other))
                self.assertIsNotNone(angle, (width,height,target))
                self.assertLess(abs(ew.angle_delta(angle,target)),1.5,(width,height,target,angle))
                self.assertLess(abs(cv.last_resize[0]-cv.last_resize[1]),.002)
    def test_missing_and_unmatched_markers_do_not_generate_angle(self):
        cv=FakeCV()
        for im in [FakeImage(640,480,(100,100),None),FakeImage(640,480,None,(300,100)),FakeImage(640,480,(100,100),(101,100)),FakeImage(640,480,(100,100),(300,100),10000,100)]:
            self.assertIsNone(ew.analyze_camera_frame(cv,im)[0])

@unittest.skipUnless(importlib.util.find_spec('cv2') and importlib.util.find_spec('numpy'),'OpenCV / NumPy not installed')
class RealOpenCVTests(unittest.TestCase):
    def test_actual_opencv_detects_synthetic_colored_circles(self):
        import cv2
        import numpy as np
        image=np.zeros((720,1280,3),dtype=np.uint8)
        cv2.circle(image,(400,250),50,(0,0,255),-1)
        cv2.circle(image,(800,550),50,(220,200,0),-1)
        angle,_=ew.analyze_camera_frame(cv2,image)
        self.assertIsNotNone(angle)
        self.assertAlmostEqual(angle,math.degrees(math.atan2(300,400)),delta=1.5)
