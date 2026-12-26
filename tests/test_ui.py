import os
import tempfile
import unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("XDG_CONFIG_HOME",tempfile.mkdtemp(prefix="quietwatch-test-"))
from PyQt6.QtWidgets import QApplication
from quietwatch.app import MainWindow, PRESETS

class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_demo_and_controls(self):
        w=MainWindow(demo=True)
        self.assertFalse(w.running)
        w.start()
        self.assertTrue(w.running)
        for _ in range(40):w.consume(-30,-12)
        w.refresh_ui()
        self.assertGreater(w.m.rms,-40)
        w.preset.setCurrentText("Night / cautious")
        self.assertEqual(w.m.limit,PRESETS["Night / cautious"])
        w.calibration()
        self.assertEqual(w.slider.value(),-27)
        w.show_overlay();self.assertTrue(w.overlay.isVisible())
        w.stop();self.assertFalse(w.running)
        self.assertEqual(w.primary.text(),"Start monitoring")
        w.close()
if __name__=="__main__":unittest.main()
