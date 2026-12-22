import unittest
from dataclasses import dataclass, field
from src.channels.zapsnap_analysis import duplicate_candidates, list_changes

@dataclass
class Channel:
    name: str
    url: str = ''
    tvg_id: str = ''
    favorite: bool = False
    attrs: dict = field(default_factory=dict)
    def identity(self):
        return 'id:' + self.tvg_id.casefold() if self.tvg_id else 'name:' + self.name.casefold()

class AnalysisTests(unittest.TestCase):
    def test_weak_name_duplicates_are_never_automatically_removed(self):
        values=[Channel('News HD','http://a'),Channel('News HD','http://b')]
        found=duplicate_candidates(values)
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]['evidence'], ['name'])
        self.assertTrue(found[0]['review_required'])
        self.assertEqual(len(values),2)

    def test_strong_duplicate_evidence(self):
        found=duplicate_candidates([Channel('A','https://a','123'),Channel('B','https://a','123')])
        self.assertEqual(found[0]['evidence'], ['service_id','stream_url'])

    def test_added_removed_moved_modified(self):
        old=[Channel('A',tvg_id='a'),Channel('B',tvg_id='b')]
        new=[Channel('B',tvg_id='b',favorite=True),Channel('C',tvg_id='c')]
        report=list_changes(old,new)
        self.assertEqual(report['added'], ['id:c'])
        self.assertEqual(report['removed'], ['id:a'])
        self.assertEqual(report['modified'], ['id:b'])
        self.assertEqual(report['moved'], ['id:b'])

    def test_ambiguous_identity_does_not_fake_removal(self):
        old=[Channel('same',tvg_id='1'),Channel('same2',tvg_id='1')]
        new=[Channel('one',tvg_id='1')]
        result=list_changes(old,new)
        self.assertEqual(result['ambiguous'],['id:1'])
        self.assertEqual(result['removed'],[])

if __name__=='__main__':unittest.main()
