import math
import unittest
import numpy as np
from quietwatch.engine import Meter, pcm_levels, severity, FLOOR

class AudioTests(unittest.TestCase):
    def test_silence(self):
        self.assertEqual(pcm_levels(bytes(4800)),(FLOOR,FLOOR))
    def test_half_scale(self):
        data=np.full(2400,16384,dtype="<i2").tobytes()
        a,b=pcm_levels(data)
        self.assertAlmostEqual(a,-6.0206,places=3);self.assertAlmostEqual(b,a)
    def test_sine(self):
        ang=np.arange(2400)*2*math.pi*1000/48000
        data=(np.sin(ang)*16384).astype("<i2").tobytes()
        a,b=pcm_levels(data)
        self.assertAlmostEqual(a,-9.03,places=1);self.assertAlmostEqual(b,-6.02,places=1)
    def test_categories(self):
        self.assertEqual([severity(x,-32) for x in [-40,-32,-26,-20]], [0,1,2,3])
    def test_attack_and_release(self):
        m=Meter()
        m.update(-10,-2)
        self.assertEqual(m.state,0)
        for _ in range(30):m.update(-10,-2)
        self.assertEqual(m.state,3)
        for _ in range(150):m.update(-90,-90)
        self.assertEqual(m.state,0)
    def test_reset(self):
        m=Meter()
        for _ in range(20):m.update(-12,0)
        self.assertTrue(m.clipping);m.reset()
        self.assertEqual(m.rms,FLOOR);self.assertFalse(m.clipping)
if __name__=="__main__":unittest.main()
