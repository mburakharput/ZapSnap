"""Bounded, read-only evidence about device schema versions.

This is *not* a parser or a claim of format support. No raw source fields,
service names, or paths are returned to diagnostic clients.
"""
import re


def enigma_version(prefix: bytes) -> str | None:
    """Return only a recognized Enigma2 format header, never inferred from extension."""
    if not isinstance(prefix, bytes):
        raise TypeError('Header must be bytes.')
    line = prefix[:128].split(b'\n', 1)[0].rstrip(b'\r')
    match = re.fullmatch(rb'eDVB services /([0-9]{1,2})/', line)
    if match is None:
        return None
    return match.group(1).decode('ascii')


def schema_evidence(prefix: bytes) -> dict:
    """Short, privacy-minimised header facts; not sufficient to confirm compatibility."""
    version = enigma_version(prefix)
    if version is not None:
        return {'family': 'Enigma2', 'version': 'lamedb v' + version,
                'verified_reader': version == '4'}  # v5 requires per-record satellite validation
    from src.devices.panasonic_svl import MAGIC
    if prefix.startswith(MAGIC):
        return {'family': 'Panasonic', 'version': 'SVL CRC zarfı', 'verified_reader': False}
    from src.devices.philips_map30_bundle import MAGIC as PHILIPS_MAP30_MAGIC
    if prefix.startswith(PHILIPS_MAP30_MAGIC):
        return {'family': 'Philips', 'version': 'ChannelMap 30 ikili manifest', 'verified_reader': False}
    if prefix.startswith((b'SATCODX103', b'SATCODX105')):
        return {'family': 'SatcoDX', 'version': prefix[:10].decode('ascii'), 'verified_reader': False}
    if prefix.startswith(b'SQLite format 3\x00'):
        return {'family': 'SQLite', 'version': 'SQLite 3', 'verified_reader': False}
    if prefix.startswith(b'PK\x03\x04'):
        return {'family': 'ZIP', 'version': 'Bilinmiyor', 'verified_reader': False}
    head = prefix[:128].lstrip()
    if head.startswith(b'\xef\xbb\xbf'):
        head = head[3:].lstrip()
    if head.startswith(b'<'):
        if b'<TLLDATA' in head:
            return {'family': 'LG', 'version': 'GlobalClone XML', 'verified_reader': False}
        if b'<SdbRoot' in head:
            return {'family': 'Sony', 'version': 'SdbXml', 'verified_reader': False}
        if b'<MtkChannelList' in head:
            return {'family': 'Philips', 'version': 'ChannelMap XML', 'verified_reader': False}
    return {'family': 'Bilinmiyor', 'version': '', 'verified_reader': False}
