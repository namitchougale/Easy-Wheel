"""Optional pixel-level simulation using Pillow/NumPy/SciPy, not real OpenCV."""
import importlib.util
import math
from pathlib import Path
import unittest

required=('numpy','scipy','PIL')
HAS_SIM=all(importlib.util.find_spec(name) for name in required)
spec=importlib.util.spec_from_file_location('easywheel_camera_sim',Path(__file__).resolve().parents[1]/'easywheel.py')
ew=importlib.util.module_from_spec(spec);spec.loader.exec_module(ew)

@unittest.skipUnless(HAS_SIM,'Optional Pillow, NumPy, and SciPy simulation dependencies not installed')
class CameraPixelSimulation(unittest.TestCase):
    def test_printable_colors_and_geometry_under_simulated_images(self):
        import numpy as np
        from PIL import Image,ImageDraw
        from scipy import ndimage
        class ApproxCV:
            COLOR_BGR2HSV=1; RETR_EXTERNAL=1; CHAIN_APPROX_SIMPLE=1
            def resize(self,img,size):
                rgb=Image.fromarray(img[:,:,::-1]);out=rgb.resize(size,Image.Resampling.NEAREST)
                return np.asarray(out)[:,:,::-1].copy()
            def cvtColor(self,img,_):
                rgb=Image.fromarray(img[:,:,::-1]);hsv=np.asarray(rgb.convert('HSV')).copy()
                hsv[:,:,0]=(hsv[:,:,0].astype(np.uint16)*180//256).astype(np.uint8)
                return hsv
            def inRange(self,img,lo,hi):
                return np.all((img>=np.array(lo)) & (img<=np.array(hi)),axis=2)
            def bitwise_or(self,a,b):return np.logical_or(a,b)
            def findContours(self,mask,*_):
                labels,count=ndimage.label(mask)
                return [np.argwhere(labels==n) for n in range(1,count+1)],None
            def contourArea(self,c):return float(len(c))
            def moments(self,c):return {'m00':len(c),'m10':float(c[:,1].sum()),'m01':float(c[:,0].sum())}
            def line(self,*_):pass
            def circle(self,*_):pass
            def flip(self,img,_):return np.fliplr(img)
        for degrees in (-150,-90,-45,0,30,60,120,180):
            for brightness in (.6,1):
                with self.subTest(degrees=degrees,brightness=brightness):
                    im=Image.new('RGB',(1280,720),(20,20,20));d=ImageDraw.Draw(im)
                    a=(640,360);b=(int(a[0]+300*math.cos(math.radians(degrees))),int(a[1]+300*math.sin(math.radians(degrees))))
                    for (x,y),color in ((a,(239,35,60)),(b,(0,200,220))):
                        col=tuple(int(v*brightness) for v in color);d.ellipse((x-55,y-55,x+55,y+55),fill=col)
                    bgr=np.asarray(im)[:,:,::-1].copy();angle,_=ew.analyze_camera_frame(ApproxCV(),bgr)
                    self.assertIsNotNone(angle)
                    self.assertLess(abs(ew.angle_delta(angle,degrees)),1.0)
