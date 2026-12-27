"""Unit tests for safe reference-list channel ordering."""
import json
import tempfile
import unittest
from pathlib import Path

from src.channels.reference_ordering import (
    ReferenceEntry,
    apply_reference_order,
    load_reference_list,
    parse_reference_text,
)


class ReferenceOrderingTests(unittest.TestCase):
    def test_parse_text_formats_and_comments(self):
        text = "# comment\n1;TRT 1\n2\tShow TV\n3,ATV\nKanal D\n"
        entries = parse_reference_text(text)
        self.assertEqual([(e.position, e.name) for e in entries], [
            (1, 'TRT 1'), (2, 'Show TV'), (3, 'ATV'), (4, 'Kanal D'),
        ])

    def test_unique_name_and_service_key_priority(self):
        channels = [
            {'name': 'ATV', 'attrs': {'original_network_id': 1, 'transport_stream_id': 2, 'service_id': 3}},
            {'name': 'TRT 1', 'attrs': {'original_network_id': 1, 'transport_stream_id': 2, 'service_id': 1}},
            {'name': 'Other', 'attrs': {}},
        ]
        ref = (
            ReferenceEntry(1, 'TRT 1 HD', '1:2:1'),
            ReferenceEntry(2, 'atv'),
        )
        res = apply_reference_order(channels, ref)
        self.assertEqual([c['name'] for c in res.ordered], ['TRT 1', 'ATV', 'Other'])
        self.assertEqual(res.matched_count, 2)
        self.assertEqual(res.unmatched_count, 1)
        self.assertEqual(res.ambiguous_count, 0)

    def test_ambiguous_duplicates_are_skipped_not_guessed(self):
        channels = [
            {'name': 'News', 'attrs': {}},
            {'name': 'News', 'attrs': {}},
            {'name': 'Sport', 'attrs': {}},
        ]
        ref = (ReferenceEntry(1, 'News'), ReferenceEntry(2, 'Sport'))
        res = apply_reference_order(channels, ref)
        self.assertEqual([c['name'] for c in res.ordered], ['Sport', 'News', 'News'])
        self.assertEqual(res.matched_count, 1)
        self.assertEqual(res.ambiguous_count, 1)

    def test_load_json_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'ref.json'
            p.write_text(json.dumps([{'name': 'TRT 1', 'attrs': {'original_network_id': 1, 'transport_stream_id': 10, 'service_id': 100}}]), encoding='utf-8')
            entries = load_reference_list(p)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].service_key, '1:10:100')


if __name__ == '__main__':
    unittest.main()
