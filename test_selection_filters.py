import unittest
from kanal_editor_v046 import App,Channel,MultiSelection

class SelectionFilterTests(unittest.TestCase):
    def setUp(self):
        App._auto_logo_check=lambda self:None
        self.app=App();self.app.geometry('1000x700');self.app.update()
        self.app.channels=[Channel('TEST HD',attrs={'broadcast_format':'HD','encryption':'FTA'}),
            Channel('TEST FHD',attrs={'broadcast_format':'FHD','encryption':'FTA'}),
            Channel('TEST SD',attrs={'broadcast_format':'SD','encryption':'scrambled'})]
        self.app.refresh();self.app.update()
    def tearDown(self):
        for job in self.app.tk.call('after','info'): self.app.after_cancel(job)
        self.app.destroy()
    def test_control_a_only_visible_and_entry_shortcut(self):
        a=self.app
        a.quality_filter.set(['HD','FHD']);a.refresh();a.update()
        a.tree.focus_force();a.update();a.tree.event_generate('<Control-a>');a.update()
        self.assertEqual(set(a.tree.selection()),{'0','1'})
        self.assertEqual(a.selection_count.get(),'2 kanal seçili')
        self.assertFalse(a.dirty)
    def test_filter_or_within_and_between_and_reset(self):
        a=self.app
        a.quality_filter.set(['HD','FHD']);a.encryption_filter.set(['Şifresiz']);a.refresh()
        self.assertEqual(a.tree.get_children(),('0','1'))
        a.encryption_filter.set(['Şifreli']);a.refresh();self.assertEqual(a.tree.get_children(),())
        a.reset_filters();self.assertEqual(len(a.tree.get_children()),3)
        self.assertEqual(a.quality_filter.selected,set())
    def test_popup_checks_apply_together(self):
        a=self.app;a.quality_box._open();a.update()
        def descendants(w):
            for child in w.winfo_children():
                yield child
                yield from descendants(child)
        widgets=list(descendants(a.quality_box.popup))
        for text in ('HD','FHD'):
            next(w for w in widgets if w.winfo_class()=='TCheckbutton' and w.cget('text')==text).invoke()
        a.update()
        self.assertTrue(a.quality_box.popup.winfo_exists())
        self.assertFalse(any(w.winfo_class()=='TButton' for w in widgets))
        self.assertEqual(a.quality_box.popup.winfo_rooty(),a.quality_box.winfo_rooty()+a.quality_box.winfo_height())
        self.assertEqual(a.quality_filter.selected,{'HD','FHD'})
        self.assertEqual(a.tree.get_children(),('0','1'))
    def test_dropdown_is_embedded_single_and_dismisses(self):
        a=self.app
        a.quality_box._open();a.update()
        first=a.quality_box.popup
        self.assertEqual(first.winfo_toplevel(),a)
        self.assertEqual(first.winfo_manager(),'place')
        a.country_box._open();a.update()
        self.assertFalse(first.winfo_exists())
        self.assertIsNone(a.quality_box.popup)
        self.assertIsNotNone(a.country_box.popup)
        a.country_box._outside(type('Event',(),{'widget':a.tree})())
        self.assertIsNone(a.country_box.popup)
        a.quality_box._open();a.update()
        a.focus_force();a.update();a.event_generate('<Escape>');a.update()
        self.assertIsNone(a.quality_box.popup)
        self.assertEqual(a.tree.heading('confidence','text'),'Kategori Eşleşmesi')

    def test_dynamic_cas_keeps_valid_multiselect(self):
        a=self.app
        a.channels=[Channel('A',attrs={'encryption':'A/B'}),Channel('B',attrs={'encryption':'C'})]
        a._update_cas_options();a.cas_filter.set(['A','C']);a.refresh()
        self.assertEqual(len(a.tree.get_children()),2)
        a.channels=[a.channels[0]];a._update_cas_options()
        self.assertEqual(a.cas_filter.selected,{'A'})

if __name__=='__main__':unittest.main()
