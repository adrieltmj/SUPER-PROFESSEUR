"""AES-GCM wrapper around authenticated offline TITAN exchange packets."""
import json
import secrets
import re
from .science import canonical
from .titan_exchange import MAX_BYTES,unseal

MAGIC=b"SP-TITAN-AEAD-1"
def context(kind,worker,key):
    if kind not in ("job","result") or not isinstance(worker,str) or not re.fullmatch("[A-Za-z0-9_-]{1,40}",worker) or not isinstance(key,bytes) or len(key)!=32:
        raise ValueError("Invalid exchange context or AES-256 key")
    return MAGIC+b"\0"+kind.encode()+b"\0"+worker.encode()

def encrypt_packet(packet,kind,worker,encryption_key,authentication_key):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    aad=context(kind,worker,encryption_key)
    if encryption_key==authentication_key:raise ValueError("Separate encryption and authentication keys required")
    unseal(packet,kind,authentication_key)
    raw=canonical(packet).encode()
    if len(raw)>MAX_BYTES:raise ValueError("Packet exceeds size limit")
    nonce=secrets.token_bytes(12)
    return MAGIC+nonce+AESGCM(encryption_key).encrypt(nonce,raw,aad)

def decrypt_packet(raw,kind,worker,encryption_key,authentication_key):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
    aad=context(kind,worker,encryption_key)
    if encryption_key==authentication_key:raise ValueError("Separate encryption and authentication keys required")
    n=len(MAGIC)
    if not isinstance(raw,bytes) or not raw.startswith(MAGIC) or not n+28<len(raw)<=MAX_BYTES+n+28:
        raise ValueError("Invalid encrypted packet size or format")
    try:
        clear=AESGCM(encryption_key).decrypt(raw[n:n+12],raw[n+12:],aad)
        packet=json.loads(clear)
    except (InvalidTag,UnicodeError,ValueError,RecursionError) as exc:raise ValueError("Encrypted packet rejected") from exc
    unseal(packet,kind,authentication_key)
    # Existing check_job/Dispatch and verify/collect are still mandatory.
    return packet
