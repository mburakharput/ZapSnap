"""Ed25519 signature verification with strict point checks.

Prefer PyNaCl/libsodium when available. Fall back to cryptography, but first
reject non-canonical or small-subgroup public keys / signature points so the
behavior stays compatible with the stricter test vectors.
"""
try:
    import _cffi_backend  # Optional PyNaCl runtime dependency in frozen builds.
except Exception:
    _cffi_backend = None

try:
    from nacl.signing import VerifyKey as _NaclVerifyKey
    from nacl.exceptions import BadSignatureError as _NaclBadSignatureError
except Exception:
    _NaclVerifyKey = None
    _NaclBadSignatureError = Exception

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
except Exception:
    Ed25519PublicKey = None

_P = 2**255 - 19
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_I = pow(2, (_P - 1) // 4, _P)
_L = 2**252 + 27742317777372353535851937790883648493


def _xrecover(y):
    xx = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P)
    x = pow(xx, (_P + 3) // 8, _P)
    if (x * x - xx) % _P != 0:
        x = (x * _I) % _P
    if (x * x - xx) % _P != 0:
        raise ValueError('not on curve')
    return x


def _decode_point(data):
    if not isinstance(data, (bytes, bytearray)) or len(data) != 32:
        raise ValueError('bad point length')
    raw = bytes(data)
    sign = raw[31] >> 7
    y = int.from_bytes(raw, 'little') & ((1 << 255) - 1)
    if y >= _P:
        raise ValueError('bad y')
    x = _xrecover(y)
    if (x & 1) != sign:
        x = (_P - x) % _P
    return x, y


def _edwards_add(p, q):
    (x1, y1), (x2, y2) = p, q
    denom_x = pow((1 + _D * x1 * x2 * y1 * y2) % _P, _P - 2, _P)
    denom_y = pow((1 - _D * x1 * x2 * y1 * y2) % _P, _P - 2, _P)
    x3 = ((x1 * y2 + x2 * y1) * denom_x) % _P
    y3 = ((y1 * y2 + x1 * x2) * denom_y) % _P
    return x3, y3


def _scalar_mult(point, scalar):
    result = (0, 1)
    addend = point
    n = int(scalar)
    while n > 0:
        if n & 1:
            result = _edwards_add(result, addend)
        addend = _edwards_add(addend, addend)
        n >>= 1
    return result


def _strict_point_ok(data):
    try:
        point = _decode_point(data)
    except ValueError:
        return False
    if point == (0, 1):
        return False
    # Main subgroup check: torsion points fail because [L]P != identity.
    return _scalar_mult(point, _L) == (0, 1)


def verify(public_key, message, signature):
    if (not isinstance(public_key, bytes) or not isinstance(signature, bytes)
            or len(public_key) != 32 or len(signature) != 64):
        return False
    if not _strict_point_ok(public_key) or not _strict_point_ok(signature[:32]):
        return False
    s = int.from_bytes(signature[32:], 'little')
    if s >= _L:
        return False
    if _NaclVerifyKey is not None:
        try:
            _NaclVerifyKey(public_key).verify(message, signature)
            return True
        except (_NaclBadSignatureError, ValueError, TypeError):
            return False
    if Ed25519PublicKey is None:
        return False
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(signature, message)
        return True
    except Exception:
        return False
