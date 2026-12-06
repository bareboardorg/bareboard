#!/usr/bin/env python3
"""verify_bareseal.py — check a BareSeal seal, with no dependencies.

BareSeal is BareBoard's own cryptographic language: SHA-256 and SHA-512
implemented from FIPS 180-4, Ed25519 from RFC 8032, and a strict,
human-readable manifest grammar (SPEC.md in the BareSeal package).
This single file contains the whole implementation, assembled verbatim
from the BareSeal package by build_verifier.py. It uses only the
Python 3 standard library, and its cryptographic core never touches
hashlib or any other crypto library — every digest and signature is
recomputed here, from the specifications.

Usage:
    python3 verify_bareseal.py TREE --key bareseal.pub [--manifest site.bareseal]

Exit status 0 and a final "VERDICT: SEALED" line mean every file in
the tree matches the signed manifest. Anything else is BROKEN, and the
report says exactly which file or check failed.
"""

# =====================================================================
# BareSeal module: sha256
# =====================================================================

"""SHA-256, implemented from scratch from FIPS 180-4.

No hashlib, no crypto library: the compression function below is the
specification's mathematics written out directly — the round constants
K (first 32 bits of the fractional parts of the cube roots of the first
64 primes), the initial hash value (fractional parts of the square roots
of the first 8 primes), and the message schedule and round functions of
FIPS 180-4 sections 4.1.2 and 6.2.

Provides a hashlib-shaped interface (update / digest / hexdigest / copy)
so the rest of BareSeal can stream large files through it.
"""

import struct

_MASK32 = 0xFFFFFFFF

_K32 = (
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5,
    0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3,
    0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC,
    0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7,
    0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13,
    0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3,
    0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5,
    0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208,
    0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
)

_H0_32 = (
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
)


def _compress32(state, block):
    """One SHA-256 compression over a 64-byte block (FIPS 180-4 6.2.2)."""
    w = list(struct.unpack(">16I", block))
    for i in range(16, 64):
        x = w[i - 15]
        s0 = ((x >> 7) | (x << 25)) ^ ((x >> 18) | (x << 14)) ^ (x >> 3)
        y = w[i - 2]
        s1 = ((y >> 17) | (y << 15)) ^ ((y >> 19) | (y << 13)) ^ (y >> 10)
        w.append((w[i - 16] + s0 + w[i - 7] + s1) & _MASK32)

    a, b, c, d, e, f, g, h = state
    for i in range(64):
        s1 = ((e >> 6) | (e << 26)) ^ ((e >> 11) | (e << 21)) ^ \
             ((e >> 25) | (e << 7))
        ch = (e & f) ^ (~e & g)
        t1 = (h + s1 + ch + _K32[i] + w[i]) & _MASK32
        s0 = ((a >> 2) | (a << 30)) ^ ((a >> 13) | (a << 19)) ^ \
             ((a >> 22) | (a << 10))
        maj = (a & b) ^ (a & c) ^ (b & c)
        t2 = (s0 + maj) & _MASK32
        h = g
        g = f
        f = e
        e = (d + t1) & _MASK32
        d = c
        c = b
        b = a
        a = (t1 + t2) & _MASK32

    return tuple((s + v) & _MASK32
                 for s, v in zip(state, (a, b, c, d, e, f, g, h)))


class SHA256:
    """Streaming SHA-256. digest_size 32, block_size 64."""

    digest_size = 32
    block_size = 64
    name = "sha256"

    def __init__(self, data=b""):
        self._state = _H0_32
        self._buf = b""
        self._len = 0
        if data:
            self.update(data)

    def update(self, data):
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("SHA256.update() requires a bytes-like object")
        data = self._buf + bytes(data)
        self._len += len(data) - len(self._buf)
        full = len(data) - (len(data) % 64)
        state = self._state
        for off in range(0, full, 64):
            state = _compress32(state, data[off:off + 64])
        self._state = state
        self._buf = data[full:]
        return None

    def copy(self):
        other = SHA256()
        other._state = self._state
        other._buf = self._buf
        other._len = self._len
        return other

    def digest(self):
        clone = self.copy()
        bit_len = clone._len * 8
        clone.update(b"\x80")
        while len(clone._buf) != 56:
            clone.update(b"\x00")
        clone.update(struct.pack(">Q", bit_len))
        return struct.pack(">8I", *clone._state)

    def hexdigest(self):
        return self.digest().hex()


def sha256(data=b""):
    """One-shot SHA-256 digest of *data* (bytes)."""
    return SHA256(data).digest()


def sha256_hex(data=b""):
    return SHA256(data).hexdigest()

# =====================================================================
# BareSeal module: sha512
# =====================================================================

"""SHA-512, implemented from scratch from FIPS 180-4.

No hashlib, no crypto library: the compression function below is the
specification's mathematics written out directly — the round constants
K (first 64 bits of the fractional parts of the cube roots of the first
80 primes), the initial hash value (fractional parts of the square roots
of the first 8 primes), and the message schedule and round functions of
FIPS 180-4 sections 4.1.3 and 6.3.

Provides a hashlib-shaped interface (update / digest / hexdigest / copy)
so the rest of BareSeal can stream large files through it.
"""

import struct

_MASK64 = 0xFFFFFFFFFFFFFFFF

_K64 = (
    0x428A2F98D728AE22, 0x7137449123EF65CD, 0xB5C0FBCFEC4D3B2F, 0xE9B5DBA58189DBBC,
    0x3956C25BF348B538, 0x59F111F1B605D019, 0x923F82A4AF194F9B, 0xAB1C5ED5DA6D8118,
    0xD807AA98A3030242, 0x12835B0145706FBE, 0x243185BE4EE4B28C, 0x550C7DC3D5FFB4E2,
    0x72BE5D74F27B896F, 0x80DEB1FE3B1696B1, 0x9BDC06A725C71235, 0xC19BF174CF692694,
    0xE49B69C19EF14AD2, 0xEFBE4786384F25E3, 0x0FC19DC68B8CD5B5, 0x240CA1CC77AC9C65,
    0x2DE92C6F592B0275, 0x4A7484AA6EA6E483, 0x5CB0A9DCBD41FBD4, 0x76F988DA831153B5,
    0x983E5152EE66DFAB, 0xA831C66D2DB43210, 0xB00327C898FB213F, 0xBF597FC7BEEF0EE4,
    0xC6E00BF33DA88FC2, 0xD5A79147930AA725, 0x06CA6351E003826F, 0x142929670A0E6E70,
    0x27B70A8546D22FFC, 0x2E1B21385C26C926, 0x4D2C6DFC5AC42AED, 0x53380D139D95B3DF,
    0x650A73548BAF63DE, 0x766A0ABB3C77B2A8, 0x81C2C92E47EDAEE6, 0x92722C851482353B,
    0xA2BFE8A14CF10364, 0xA81A664BBC423001, 0xC24B8B70D0F89791, 0xC76C51A30654BE30,
    0xD192E819D6EF5218, 0xD69906245565A910, 0xF40E35855771202A, 0x106AA07032BBD1B8,
    0x19A4C116B8D2D0C8, 0x1E376C085141AB53, 0x2748774CDF8EEB99, 0x34B0BCB5E19B48A8,
    0x391C0CB3C5C95A63, 0x4ED8AA4AE3418ACB, 0x5B9CCA4F7763E373, 0x682E6FF3D6B2B8A3,
    0x748F82EE5DEFB2FC, 0x78A5636F43172F60, 0x84C87814A1F0AB72, 0x8CC702081A6439EC,
    0x90BEFFFA23631E28, 0xA4506CEBDE82BDE9, 0xBEF9A3F7B2C67915, 0xC67178F2E372532B,
    0xCA273ECEEA26619C, 0xD186B8C721C0C207, 0xEADA7DD6CDE0EB1E, 0xF57D4F7FEE6ED178,
    0x06F067AA72176FBA, 0x0A637DC5A2C898A6, 0x113F9804BEF90DAE, 0x1B710B35131C471B,
    0x28DB77F523047D84, 0x32CAAB7B40C72493, 0x3C9EBE0A15C9BEBC, 0x431D67C49C100D4C,
    0x4CC5D4BECB3E42B6, 0x597F299CFC657E2A, 0x5FCB6FAB3AD6FAEC, 0x6C44198C4A475817,
)

_H0_64 = (
    0x6A09E667F3BCC908, 0xBB67AE8584CAA73B, 0x3C6EF372FE94F82B, 0xA54FF53A5F1D36F1,
    0x510E527FADE682D1, 0x9B05688C2B3E6C1F, 0x1F83D9ABFB41BD6B, 0x5BE0CD19137E2179,
)


def _compress64(state, block):
    """One SHA-512 compression over a 128-byte block (FIPS 180-4 6.3.2)."""
    w = list(struct.unpack(">16Q", block))
    for i in range(16, 80):
        x = w[i - 15]
        s0 = ((x >> 1) | (x << 63)) ^ ((x >> 8) | (x << 56)) ^ (x >> 7)
        y = w[i - 2]
        s1 = ((y >> 19) | (y << 45)) ^ ((y >> 61) | (y << 3)) ^ (y >> 6)
        w.append((w[i - 16] + s0 + w[i - 7] + s1) & _MASK64)

    a, b, c, d, e, f, g, h = state
    for i in range(80):
        s1 = ((e >> 14) | (e << 50)) ^ ((e >> 18) | (e << 46)) ^ \
             ((e >> 41) | (e << 23))
        ch = (e & f) ^ (~e & g)
        t1 = (h + s1 + ch + _K64[i] + w[i]) & _MASK64
        s0 = ((a >> 28) | (a << 36)) ^ ((a >> 34) | (a << 30)) ^ \
             ((a >> 39) | (a << 25))
        maj = (a & b) ^ (a & c) ^ (b & c)
        t2 = (s0 + maj) & _MASK64
        h = g
        g = f
        f = e
        e = (d + t1) & _MASK64
        d = c
        c = b
        b = a
        a = (t1 + t2) & _MASK64

    return tuple((s + v) & _MASK64
                 for s, v in zip(state, (a, b, c, d, e, f, g, h)))


class SHA512:
    """Streaming SHA-512. digest_size 64, block_size 128."""

    digest_size = 64
    block_size = 128
    name = "sha512"

    def __init__(self, data=b""):
        self._state = _H0_64
        self._buf = b""
        self._len = 0
        if data:
            self.update(data)

    def update(self, data):
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("SHA512.update() requires a bytes-like object")
        data = self._buf + bytes(data)
        self._len += len(data) - len(self._buf)
        full = len(data) - (len(data) % 128)
        state = self._state
        for off in range(0, full, 128):
            state = _compress64(state, data[off:off + 128])
        self._state = state
        self._buf = data[full:]
        return None

    def copy(self):
        other = SHA512()
        other._state = self._state
        other._buf = self._buf
        other._len = self._len
        return other

    def digest(self):
        clone = self.copy()
        bit_len = clone._len * 8
        clone.update(b"\x80")
        while len(clone._buf) != 112:
            clone.update(b"\x00")
        clone.update(struct.pack(">QQ", 0, bit_len))
        return struct.pack(">8Q", *clone._state)

    def hexdigest(self):
        return self.digest().hex()


def sha512(data=b""):
    """One-shot SHA-512 digest of *data* (bytes)."""
    return SHA512(data).digest()


def sha512_hex(data=b""):
    return SHA512(data).hexdigest()

# =====================================================================
# BareSeal module: ed25519
# =====================================================================

"""Ed25519 signatures, implemented from RFC 8032 section 5.1.

Written from the specification's mathematics: the twisted Edwards curve
-x^2 + y^2 = 1 + d x^2 y^2 over GF(q), q = 2^255 - 19, with
d = -121665/121666 mod q, the base point B with y = 4/5, and the group
order L = 2^252 + 27742317777372353535851937790883648493. Hashing is
BareSeal's own SHA-512 (the module next door); no crypto library is
involved at any point.

Point arithmetic uses the affine addition formulas of RFC 8032 5.1.4
with modular inversion by Fermat's little theorem. That is not the
fastest possible Ed25519, but it is short, auditable, and more than fast
enough for sealing manifests. NOTE: like most pure-Python code this is
not constant-time; BareSeal signs offline, on the owner's machine, and
the threat model in SPEC.md says so.
"""


Q = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493


def _inv(x):
    return pow(x, Q - 2, Q)


D = (-121665 * _inv(121666)) % Q
I = pow(2, (Q - 1) // 4, Q)  # sqrt(-1) mod q


def _xrecover(y):
    """Recover the even x for a y on the curve (RFC 8032 5.1.3)."""
    xx = (y * y - 1) * _inv(D * y * y + 1) % Q
    x = pow(xx, (Q + 3) // 8, Q)
    if (x * x - xx) % Q != 0:
        x = (x * I) % Q
    if (x * x - xx) % Q != 0:
        raise ValueError("no square root: point is not on the curve")
    if x & 1:
        x = Q - x
    return x


_BY = (4 * _inv(5)) % Q
_BX = _xrecover(_BY)
B = (_BX, _BY)          # the base point
_IDENTITY = (0, 1)


def _point_add(p, r):
    """Twisted-Edwards addition for a = -1 (RFC 8032 5.1.4)."""
    x1, y1 = p
    x2, y2 = r
    t = D * x1 * x2 * y1 * y2 % Q
    x3 = (x1 * y2 + x2 * y1) * _inv(1 + t) % Q
    y3 = (y1 * y2 + x1 * x2) * _inv(1 - t) % Q
    return (x3, y3)


def _scalarmult(point, scalar):
    result = _IDENTITY
    addend = point
    while scalar:
        if scalar & 1:
            result = _point_add(result, addend)
        addend = _point_add(addend, addend)
        scalar >>= 1
    return result


def _encode_point(point):
    x, y = point
    bits = [(y >> i) & 1 for i in range(255)] + [x & 1]
    out = bytearray(32)
    for i, bit in enumerate(bits):
        if bit:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)


def _decode_point(data):
    if len(data) != 32:
        raise ValueError("encoded point must be 32 bytes")
    y = sum(((byte >> j) & 1) << (8 * i + j)
            for i, byte in enumerate(data) for j in range(8))
    sign = (y >> 255) & 1
    y &= (1 << 255) - 1
    if y >= Q:
        raise ValueError("encoded y is out of range")
    x = _xrecover(y)
    if (x & 1) != sign:
        x = Q - x
    if x == 0 and sign:
        raise ValueError("invalid encoding: x = 0 with sign bit set")
    return (x, y)


def _clamp(h32):
    a = int.from_bytes(h32, "little")
    a &= (1 << 254) - 8
    a |= (1 << 254)
    return a


def publickey(seed):
    """Derive the 32-byte Ed25519 public key from a 32-byte seed."""
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    h = sha512(seed)
    a = _clamp(h[:32])
    return _encode_point(_scalarmult(B, a))


def sign(seed, message):
    """Produce the 64-byte Ed25519 signature of *message* under *seed*."""
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    h = sha512(seed)
    a = _clamp(h[:32])
    prefix = h[32:]
    public = _encode_point(_scalarmult(B, a))
    r = int.from_bytes(sha512(prefix + message), "little") % L
    r_point = _scalarmult(B, r)
    r_enc = _encode_point(r_point)
    k = int.from_bytes(sha512(r_enc + public + message), "little") % L
    s = (r + k * a) % L
    return r_enc + s.to_bytes(32, "little")


def verify(public, message, signature):
    """Return True iff *signature* is a valid Ed25519 signature.

    Follows the verification equation of RFC 8032 5.1.7:
    [S]B == R + [H(R || A || M)]A, with S required to be in [0, L).
    Malformed input of any kind returns False, never raises.
    """
    if len(public) != 32 or len(signature) != 64:
        return False
    r_enc = signature[:32]
    s = int.from_bytes(signature[32:], "little")
    if s >= L:
        return False
    try:
        a_point = _decode_point(public)
        r_point = _decode_point(r_enc)
    except ValueError:
        return False
    k = int.from_bytes(sha512(r_enc + public + message), "little") % L
    left = _scalarmult(B, s)
    right = _point_add(r_point, _scalarmult(a_point, k))
    return left == right

# =====================================================================
# BareSeal module: manifest
# =====================================================================

"""The BareSeal manifest language: building, canonical form, strict parsing.

A manifest is a UTF-8 text document, LF line endings, exactly this shape
(see SPEC.md for the full grammar):

    bareseal/1
    site: bareboard.org
    sealed-at: 2026-12-05T18:05:00Z
    key-id: ed25519:sha256:<64 lowercase hex>
    files: 3528
    bytes: 963541120
    root: sha512:<128 lowercase hex>
    ---
    F <size> <64 lowercase hex sha256> <path>
    ... one per file, paths strictly increasing by UTF-8 byte order ...
    ---
    signature: ed25519:<128 lowercase hex>

The signature covers every byte before the "signature:" line. The tree
root is the SHA-512 of the file block exactly as it appears between the
two "---" lines. The parser in this module rejects anything that is not
in canonical form — there is no lenient mode.
"""

import re


FORMAT_LINE = "bareseal/1"
SEPARATOR = "---"

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_HEX128 = re.compile(r"^[0-9a-f]{128}$")
_UINT = re.compile(r"^(0|[1-9][0-9]*)$")
_TIMESTAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
_SITE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-]*$")


class ManifestError(ValueError):
    """Raised when a manifest is not well-formed BareSeal."""


class Entry:
    __slots__ = ("path", "size", "sha256_hex")

    def __init__(self, path, size, sha256_hex):
        self.path = path
        self.size = size
        self.sha256_hex = sha256_hex

    def __eq__(self, other):
        return (isinstance(other, Entry) and self.path == other.path
                and self.size == other.size
                and self.sha256_hex == other.sha256_hex)

    def __repr__(self):
        return "Entry(%r, %r, %r)" % (self.path, self.size, self.sha256_hex)


class Manifest:
    __slots__ = ("site", "sealed_at", "key_fingerprint", "entries",
                 "root_hex", "signature", "signed_bytes")

    def __init__(self, site, sealed_at, key_fingerprint, entries,
                 root_hex, signature, signed_bytes):
        self.site = site
        self.sealed_at = sealed_at
        self.key_fingerprint = key_fingerprint
        self.entries = entries
        self.root_hex = root_hex
        self.signature = signature
        self.signed_bytes = signed_bytes


def key_fingerprint(public_key):
    """A key's identity in BareSeal: SHA-256 of the raw public key."""
    return sha256(bytes(public_key)).hex()


def validate_path(path):
    """Enforce the BareSeal path rules; raise ManifestError if broken."""
    if not isinstance(path, str) or not path:
        raise ManifestError("empty path")
    if path.startswith("/") or path.endswith("/"):
        raise ManifestError("path must be relative and name a file: %r" % path)
    if "\\" in path:
        raise ManifestError("backslash in path: %r" % path)
    for ch in path:
        if ord(ch) < 0x20 or ord(ch) == 0x7F:
            raise ManifestError("control character in path: %r" % path)
    for part in path.split("/"):
        if part in ("", ".", ".."):
            raise ManifestError("bad path component in %r" % path)
    return path


def format_file_line(entry):
    return "F %d %s %s\n" % (entry.size, entry.sha256_hex, entry.path)


def file_block_bytes(entries):
    return "".join(format_file_line(e) for e in entries).encode("utf-8")


def compute_root(entries):
    """Tree root: SHA-512 of the file block, exactly as written."""
    return sha512(file_block_bytes(entries)).hex()


def build_unsigned(site, sealed_at, fingerprint, entries):
    """Assemble the canonical manifest bytes, without the signature line.

    *entries* must already be in canonical (UTF-8 byte) path order.
    Returns (unsigned_bytes, root_hex).
    """
    if not _SITE.match(site or ""):
        raise ManifestError("bad site name: %r" % (site,))
    if not _TIMESTAMP.match(sealed_at or ""):
        raise ManifestError("bad timestamp: %r" % (sealed_at,))
    if not _HEX64.match(fingerprint or ""):
        raise ManifestError("bad key fingerprint: %r" % (fingerprint,))
    previous = None
    total_bytes = 0
    for entry in entries:
        validate_path(entry.path)
        if not _HEX64.match(entry.sha256_hex):
            raise ManifestError("bad sha256 for %r" % entry.path)
        if entry.size < 0:
            raise ManifestError("negative size for %r" % entry.path)
        key = entry.path.encode("utf-8")
        if previous is not None and key <= previous:
            raise ManifestError("entries out of order or duplicated at %r"
                                % entry.path)
        previous = key
        total_bytes += entry.size
    root_hex = compute_root(entries)
    lines = [
        FORMAT_LINE + "\n",
        "site: %s\n" % site,
        "sealed-at: %s\n" % sealed_at,
        "key-id: ed25519:sha256:%s\n" % fingerprint,
        "files: %d\n" % len(entries),
        "bytes: %d\n" % total_bytes,
        "root: sha512:%s\n" % root_hex,
        SEPARATOR + "\n",
    ]
    head = "".join(lines).encode("utf-8")
    return head + file_block_bytes(entries) + (SEPARATOR + "\n").encode(), root_hex


def build_manifest(site, sealed_at, fingerprint, entries, signature):
    """Full manifest bytes: unsigned part plus the signature line."""
    unsigned, _ = build_unsigned(site, sealed_at, fingerprint, entries)
    if len(signature) != 64:
        raise ManifestError("signature must be 64 bytes")
    return unsigned + ("signature: ed25519:%s\n" % signature.hex()).encode()


def _header_value(line, name):
    prefix = name + ": "
    if not line.startswith(prefix):
        raise ManifestError("expected %r line, found %r" % (name, line))
    return line[len(prefix):]


def parse_manifest(data):
    """Parse manifest bytes strictly. Returns a Manifest.

    Raises ManifestError on any deviation from the canonical grammar,
    including a root, file count, or byte total that does not match the
    file block. Signature *validity* is not checked here (that needs the
    key); structural truth is.
    """
    if not isinstance(data, (bytes, bytearray)):
        raise ManifestError("manifest must be bytes")
    data = bytes(data)
    if b"\r" in data:
        raise ManifestError("carriage returns are not allowed")
    if not data.endswith(b"\n") or data.endswith(b"\n\n"):
        raise ManifestError("manifest must end with exactly one newline")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ManifestError("manifest is not valid UTF-8: %s" % exc)
    lines = text[:-1].split("\n")
    if len(lines) < 10:
        raise ManifestError("manifest is too short")
    if lines[0] != FORMAT_LINE:
        raise ManifestError("first line must be %r" % FORMAT_LINE)
    site = _header_value(lines[1], "site")
    if not _SITE.match(site):
        raise ManifestError("bad site name: %r" % site)
    sealed_at = _header_value(lines[2], "sealed-at")
    if not _TIMESTAMP.match(sealed_at):
        raise ManifestError("bad timestamp: %r" % sealed_at)
    key_id = _header_value(lines[3], "key-id")
    if not key_id.startswith("ed25519:sha256:"):
        raise ManifestError("bad key-id: %r" % key_id)
    fingerprint = key_id[len("ed25519:sha256:"):]
    if not _HEX64.match(fingerprint):
        raise ManifestError("bad key fingerprint: %r" % fingerprint)
    files_s = _header_value(lines[4], "files")
    bytes_s = _header_value(lines[5], "bytes")
    if not _UINT.match(files_s) or not _UINT.match(bytes_s):
        raise ManifestError("bad files/bytes header")
    declared_files = int(files_s)
    declared_bytes = int(bytes_s)
    root_s = _header_value(lines[6], "root")
    if not root_s.startswith("sha512:"):
        raise ManifestError("bad root header: %r" % root_s)
    root_hex = root_s[len("sha512:"):]
    if not _HEX128.match(root_hex):
        raise ManifestError("bad root hash")
    if lines[7] != SEPARATOR:
        raise ManifestError("missing separator after header")

    sig_line = lines[-1]
    if not sig_line.startswith("signature: ed25519:"):
        raise ManifestError("last line must be the signature line")
    sig_hex = sig_line[len("signature: ed25519:"):]
    if not _HEX128.match(sig_hex):
        raise ManifestError("bad signature encoding")
    if lines[-2] != SEPARATOR:
        raise ManifestError("missing separator before signature")

    file_lines = lines[8:-2]
    if len(file_lines) != declared_files:
        raise ManifestError("files header says %d, block has %d lines"
                            % (declared_files, len(file_lines)))
    entries = []
    previous = None
    total_bytes = 0
    for line in file_lines:
        parts = line.split(" ", 3)
        if len(parts) != 4 or parts[0] != "F":
            raise ManifestError("malformed file line: %r" % line)
        _, size_s, sha_hex, path = parts
        if not _UINT.match(size_s):
            raise ManifestError("bad size in line: %r" % line)
        if not _HEX64.match(sha_hex):
            raise ManifestError("bad sha256 in line: %r" % line)
        validate_path(path)
        key = path.encode("utf-8")
        if previous is not None and key <= previous:
            raise ManifestError("file lines out of order or duplicated at %r"
                                % path)
        previous = key
        size = int(size_s)
        total_bytes += size
        entries.append(Entry(path, size, sha_hex))
    if total_bytes != declared_bytes:
        raise ManifestError("bytes header says %d, block sums to %d"
                            % (declared_bytes, total_bytes))
    if compute_root(entries) != root_hex:
        raise ManifestError("root hash does not match the file block")

    signed_len = len(data) - (len(sig_line) + 1)
    return Manifest(site, sealed_at, fingerprint, entries, root_hex,
                    bytes.fromhex(sig_hex), data[:signed_len])

# =====================================================================
# BareSeal module: verify
# =====================================================================

"""BareSeal verification: re-hash a tree and check it against a manifest.

Everything is recomputed with BareSeal's own primitives — the SHA-256
of every file, the SHA-512 tree root over the file block, the key
fingerprint, and the Ed25519 signature over the canonical manifest
bytes. The verdict is all-or-nothing: SEALED only if every check passes.

This module is also concatenated into the standalone verify_bareseal.py
by build_verifier.py; it therefore refers to its sibling modules only
through the three import lines below, which the assembler strips.
"""

import os
from multiprocessing import Pool


CHUNK = 1024 * 1024

# Files that carry the seal itself when a manifest lives inside the tree
# it seals. They are never artifacts; both sealer and verifier skip
# exactly these two root-level names (SPEC.md, "Self-exclusion").
UNSEALED_NAMES = ("site.bareseal", "bareseal.pub")

# Paths the host never serves, so no copy of the *served* site can ever
# contain them: everything under .github/ is repository machinery (CI
# workflows), and GitHub Pages returns 404 for the whole prefix. Sealer
# and verifier skip exactly this prefix (SPEC.md, "Host exclusion").
# The rule is deliberately narrow: dot-paths the host does serve
# (.nojekyll, .well-known/) stay sealed like any other file.
UNSEALED_PREFIXES = (".github/",)


def load_public_key(data):
    """Extract the 32-byte public key from a bareseal.pub file's bytes.

    Accepts the canonical text format published by the sealer, or a bare
    64-character lowercase hex string. Anything else is an error.
    """
    try:
        text = bytes(data).decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("public key file is not UTF-8 text")
    stripped = text.strip()
    if len(stripped) == 64 and all(c in "0123456789abcdef"
                                    for c in stripped):
        return bytes.fromhex(stripped)
    for line in text.split("\n"):
        if line.startswith("public-key: "):
            hexpart = line[len("public-key: "):].strip()
            if len(hexpart) == 64 and all(c in "0123456789abcdef"
                                          for c in hexpart):
                return bytes.fromhex(hexpart)
            raise ValueError("malformed public-key line in key file")
    raise ValueError("no public key found in key file")


def format_public_key(public_key):
    """The canonical bareseal.pub text for a 32-byte public key."""
    return (
        "bareseal-public-key/1\n"
        "algorithm: ed25519\n"
        "fingerprint: sha256:%s\n"
        "public-key: %s\n"
        % (key_fingerprint(public_key), bytes(public_key).hex())
    )


def hash_file(path):
    """(size, sha256 hex) of one file, with BareSeal's own SHA-256."""
    digest = SHA256()
    size = 0
    with open(path, "rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            size += len(block)
            digest.update(block)
    return size, digest.hexdigest()


def _hash_job(job):
    tree, path, want_size, want_sha = job
    full = os.path.join(tree, *path.split("/"))
    if os.path.islink(full):
        return (path, False, "is a symbolic link")
    if not os.path.isfile(full):
        return (path, False, "missing from tree")
    try:
        size, sha = hash_file(full)
    except OSError as exc:
        return (path, False, "unreadable: %s" % exc)
    if size != want_size:
        return (path, False, "size is %d, manifest says %d"
                % (size, want_size))
    if sha != want_sha:
        return (path, False, "sha256 mismatch")
    return (path, True, "")


def collect_tree_paths(tree):
    """All artifact paths in a tree (POSIX-style, relative), sorted."""
    found = []
    for dirpath, dirnames, filenames in os.walk(tree):
        dirnames.sort()
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, tree).replace(os.sep, "/")
            if "/" not in rel and rel in UNSEALED_NAMES:
                continue
            if rel.startswith(UNSEALED_PREFIXES):
                continue
            found.append(rel)
    found.sort(key=lambda p: p.encode("utf-8"))
    return found


def verify_tree(tree, manifest_data, public_key, jobs=1):
    """Verify *tree* against *manifest_data* under *public_key*.

    Returns (ok, report_lines). The report has a header, one verdict line
    per file, and a final "VERDICT: SEALED" or "VERDICT: BROKEN" line.
    """
    lines = []
    try:
        manifest = parse_manifest(manifest_data)
    except ManifestError as exc:
        return False, ["MANIFEST INVALID: %s" % exc, "VERDICT: BROKEN"]
    lines.append("site: %s" % manifest.site)
    lines.append("sealed-at: %s" % manifest.sealed_at)
    lines.append("files: %d" % len(manifest.entries))

    fingerprint = key_fingerprint(public_key)
    lines.append("key: ed25519:sha256:%s" % fingerprint)
    if fingerprint != manifest.key_fingerprint:
        lines.append("FAIL key: manifest names sha256:%s, the supplied "
                     "key is sha256:%s"
                     % (manifest.key_fingerprint, fingerprint))
        lines.append("VERDICT: BROKEN")
        return False, lines
    if not verify(public_key, manifest.signed_bytes, manifest.signature):
        lines.append("FAIL signature: Ed25519 signature does not verify")
        lines.append("VERDICT: BROKEN")
        return False, lines
    lines.append("signature: OK")

    jobs_list = [(tree, e.path, e.size, e.sha256_hex)
                 for e in manifest.entries]
    if jobs and jobs > 1:
        with Pool(jobs) as pool:
            results = pool.map(_hash_job, jobs_list, chunksize=32)
    else:
        results = [_hash_job(job) for job in jobs_list]

    ok = True
    listed = set()
    for path, good, detail in results:
        listed.add(path)
        if good:
            lines.append("OK %s" % path)
        else:
            ok = False
            lines.append("FAIL %s: %s" % (path, detail))
    for path in collect_tree_paths(tree):
        if path not in listed:
            ok = False
            lines.append("FAIL %s: present in tree but not in manifest"
                         % path)
    lines.append("VERDICT: %s" % ("SEALED" if ok else "BROKEN"))
    return ok, lines
# ---------------------------------------------------------------------
# Standalone command line. Everything above this line in this file is
# the BareSeal implementation itself (hashes, signatures, the manifest
# language, the verifier), assembled verbatim from the BareSeal package
# by build_verifier.py. Nothing above imports anything beyond the
# Python standard library, and nothing in the cryptographic core
# imports hashlib or any other crypto library.
# ---------------------------------------------------------------------

def _read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def _main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        prog="verify_bareseal",
        description="Verify a BareSeal-sealed tree with BareSeal's own "
                    "cryptography. Exit status 0 means SEALED.")
    parser.add_argument("tree", help="the tree to verify")
    parser.add_argument("--manifest",
                        help="path to site.bareseal "
                             "(default: <tree>/site.bareseal, then "
                             "./site.bareseal)")
    parser.add_argument("--key", required=True,
                        help="path to bareseal.pub (the public key file)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1,
                        help="parallel hashing workers (default: all "
                             "cores)")
    parser.add_argument("--quiet", action="store_true",
                        help="print only failures and the verdict")
    args = parser.parse_args(argv)

    manifest_path = args.manifest
    if manifest_path is None:
        for candidate in (os.path.join(args.tree, "site.bareseal"),
                          "site.bareseal"):
            if os.path.isfile(candidate):
                manifest_path = candidate
                break
    if manifest_path is None:
        print("no manifest found; pass --manifest")
        return 2
    try:
        manifest_data = _read_bytes(manifest_path)
        public_key = load_public_key(_read_bytes(args.key))
    except (OSError, ValueError) as exc:
        print("cannot load inputs: %s" % exc)
        print("VERDICT: BROKEN")
        return 1

    ok, lines = verify_tree(args.tree, manifest_data, public_key,
                            jobs=args.jobs)
    for line in lines:
        if args.quiet and line.startswith("OK "):
            continue
        print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    import sys
    sys.exit(_main())
