"""Offline audit of a pinned, single-GGUF Ollama legacy manifest and its blobs."""
import hashlib
import json
import os
import stat
from pathlib import Path
from logos_code_execution_policy import require_sha
from logos_code_neural_bridge import unique_object
from logos_supreme_hardening import file_identity
from logos_supreme_neural import ProvenanceNeuralBackend

MODEL = 'application/vnd.ollama.image.model'
CONFIG = 'application/vnd.docker.container.image.v1+json'
MEDIA = 'application/vnd.docker.distribution.manifest.v2+json'
AUX = {'application/vnd.ollama.image.'+x for x in ('template', 'system', 'params', 'license', 'messages')}


def read_hash(path, limit, *, capture=False):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= limit:
            raise ValueError('invalid file type or size')
        digest = hashlib.sha256()
        content = bytearray()
        count = 0
        for block in iter(lambda: stream.read(1024*1024), b''):
            count += len(block)
            if count > limit:
                raise ValueError('file exceeds bound')
            digest.update(block)
            if capture:
                content.extend(block)
        identity = file_identity(before)
        if count != before.st_size or identity != file_identity(os.fstat(stream.fileno())):
            raise ValueError('file changed while reading')
    if identity != file_identity(os.stat(path, follow_symlinks=False)):
        raise ValueError('path changed while reading')
    return digest.hexdigest(), identity, bytes(content)


def audit_store(manifest_path, blobs, manifest_digest, gguf_digest):
    """Verify bytes offline, not which weights the service actually executes."""
    require_sha(manifest_digest)
    require_sha(gguf_digest)
    path, blobs = Path(manifest_path).absolute(), Path(blobs).absolute()
    digest, identity, raw = read_hash(path, 1024*1024, capture=True)
    if digest != manifest_digest:
        raise ValueError('manifest digest mismatch')
    manifest = json.loads(raw, object_pairs_hook=unique_object)
    if (not isinstance(manifest, dict) or set(manifest) != {'schemaVersion', 'mediaType', 'config', 'layers'}
            or manifest['schemaVersion'] != 2 or manifest['mediaType'] != MEDIA):
        raise ValueError('unsupported manifest format')
    layers = manifest['layers']
    if not isinstance(layers, list) or not 1 <= len(layers) <= 16:
        raise ValueError('invalid layers')
    all_files = {path: identity}
    models = []
    for i, layer in enumerate([manifest['config'], *layers]):
        if not isinstance(layer, dict) or set(layer) != {'mediaType', 'digest', 'size'}:
            raise ValueError('unsupported layer schema')
        media, value, size = layer['mediaType'], layer['digest'], layer['size']
        if ((i == 0 and media != CONFIG) or (i != 0 and media not in AUX | {MODEL})
                or not isinstance(value, str) or not value.startswith('sha256:')
                or type(size) is not int or not 0 <= size <= (64*1024**3 if media == MODEL else 16*1024**2)):
            raise ValueError('unsupported layer')
        value = value[7:]
        require_sha(value)
        if media == MODEL:
            if models or value != gguf_digest:
                raise ValueError('exactly one reviewed merged GGUF required')
            models.append(value)
        blob = blobs / ('sha256-'+value)
        actual, ident, _ = read_hash(blob, size)
        if actual != value or ident[2] != size:
            raise ValueError('blob digest or size mismatch')
        all_files[blob] = ident
    if models != [gguf_digest]:
        raise ValueError('exactly one reviewed merged GGUF required')
    check_unchanged(all_files)
    return all_files


def check_unchanged(files):
    for path, identity in files.items():
        if identity != file_identity(os.stat(path, follow_symlinks=False)):
            raise ValueError('audited model store changed')


class StoreNeuralBackend(ProvenanceNeuralBackend):
    """Strict offline file gate; trusted service binding is still required."""
    def __init__(self, archive, model, digest, *, manifest_path, blob_dir, manifest, **kwargs):
        super().__init__(archive, model, digest, manifest=manifest, **kwargs)
        self._store = audit_store(manifest_path, blob_dir, digest, manifest['gguf_sha256'])

    def _check_model(self):
        check_unchanged(self._store)
        super()._check_model()
        check_unchanged(self._store)

    def status(self):
        return {**super().status(), 'offline_store_verified': True,
                'verified_store_files': len(self._store), 'service_weight_binding_verified': False}
