"""Run with tkinterdnd2 installed, on a Windows desktop session."""
import unittest
from kanal_editor_v046 import App, Channel

class LayoutRegression(unittest.TestCase):
    def test_panels_survive_size_changes(self):
        app=App();app.withdraw()
        errors=[]
        app.report_callback_exception=lambda *error: errors.append(error)
        try:
            app.channels=[Channel('Test '+str(i)) for i in range(427)]
            app.refresh()
            for size in ('1908x1020','800x600','1330x790','640x480','1908x1020'):
                app.geometry(size);app.deiconify();app.update()
                if not app._compact_mode:
                    boxes=[]
                    for panel in app.responsive_panels:
                        self.assertTrue(panel.winfo_ismapped())
                        self.assertGreaterEqual(panel.winfo_width(),150)
                        boxes.append((panel.winfo_x(),panel.winfo_x()+panel.winfo_width()))
                    self.assertLessEqual(boxes[0][1],boxes[1][0])
                    self.assertLessEqual(boxes[1][1],boxes[2][0])
                self.assertTrue(app.tree.winfo_ismapped())
                self.assertGreater(app.tree.winfo_width(),300)
                self.assertFalse(errors)
        finally:
            app.destroy()

if __name__=='__main__':unittest.main()
