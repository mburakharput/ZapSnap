"""Safe, pure filters and CSV exports for the verified device matrix."""
import csv
from .zapsnap_device_matrix import CAPABILITIES

def filtered_capability_rows(term='', readable_only=False):
    """UI-independent query for report export and portable regression checks."""
    terms = str(term or '').casefold().split()
    return tuple(item for item in CAPABILITIES
                 if (not readable_only or item.read_supported)
                 and all(word in ' '.join((item.family, item.schema, item.note,
                     'okunabilir' if item.read_supported else 'doğrulanmadı')).casefold()
                     for word in terms))


def device_report_csv(rows):
    """Create a spreadsheet-safe CSV report without modifying device backups."""
    import io
    output = io.StringIO(newline='')
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(('Üretici', 'Doğrulanmış şema', 'Okuma', 'Cihaza yazma', 'Sınırlar'))
    for entry in rows:
        def cell(value):
            text = str(value)
            return "'" + text if text.startswith(('=', '+', '-', '@', '\t', '\r')) else text
        writer.writerow(tuple(map(cell, (entry.family, entry.schema,
            'Evet' if entry.read_supported else 'Hayır',
            'Evet' if entry.write_supported else 'Hayır', entry.note))))
    return output.getvalue()


