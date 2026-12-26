"""Pure, safe text reports for Qt selection/filter results.

These are reports, not device backups. Original channel files are never written.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

REPORT_HEADERS = ('Kanal', 'Grup', 'Yayın adresi', 'TVG kimliği', 'Favori')


def safe_cell(value):
    """Prevent spreadsheet formula execution when opening untrusted channel names."""
    raw = str(value or '')
    if raw.lstrip().startswith(('=', '+', '-', '@')) or raw.startswith(('\t', '\r', '\n')):
        return "'" + raw
    return raw


def report_rows(channels):
    for channel in channels:
        yield (safe_cell(channel.name), safe_cell(channel.group),
               safe_cell(channel.url), safe_cell(channel.tvg_id),
               'Evet' if channel.favorite else 'Hayır')


def channels_csv_report(channels):
    """UTF-8 CSV report, never intended for re-import as a channel backup."""
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(REPORT_HEADERS)
    writer.writerows(report_rows(channels))
    return stream.getvalue()


def channels_tsv(channels):
    """Copy a selection as spreadsheet-safe TSV, without confusing line breaks."""
    lines = ['\t'.join(REPORT_HEADERS)]
    for row in report_rows(channels):
        lines.append('\t'.join(str(v).replace('\t', ' ').replace('\r', ' ').replace('\n', ' ')
                               for v in row))
    return '\n'.join(lines) + '\n'


def ensure_distinct_export_target(target, source=None):
    """Reject the active imported file, including symlink/hardlink aliases."""
    target = Path(target)
    if target.is_symlink():
        raise ValueError('Sembolik bağlantıya çıktı yazılamaz.')
    if source:
        source = Path(source)
        try:
            same = target.resolve() == source.resolve()
        except RuntimeError as exc:
            raise ValueError('Dosya yolu güvenli değil.') from exc
        if same or (target.exists() and source.exists() and target.samefile(source)):
            raise ValueError('Özgün kaynak korunur. Farklı bir çıktı dosyası seçin.')
    return target
