"""Trusted, explicit device-reader registry: match schemas, never brand or extension.

No external discovery or import from device files. Registry routes only built-in
callables; callers are responsible for bounded, read-only source parsing.
"""
from dataclasses import dataclass
from typing import Callable, Any


@dataclass(frozen=True)
class Reader:
    key: str
    family: str
    match: Callable[[Any], bool]
    parse: Callable[[Any], list]
    read_only: bool = True


def select_reader(readers, evidence):
    """Fail closed for unknown or ambiguous schemas; never guess a vendor."""
    matches = [reader for reader in readers if reader.match(evidence)]
    if not matches:
        raise ValueError('Dosya şeması için doğrulanmış okuyucu bulunamadı.')
    if len(matches) != 1:
        raise ValueError('Birden fazla okuyucu aynı şemayla eşleşti; işlem durduruldu.')
    if not matches[0].read_only:
        raise ValueError('Cihaz dosyasına yazan okuyucular desteklenmiyor.')
    return matches[0]


def run_reader(readers, evidence, payload):
    reader = select_reader(readers, evidence)
    return reader.parse(payload), reader.family
