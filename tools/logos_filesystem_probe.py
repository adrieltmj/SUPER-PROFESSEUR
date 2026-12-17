"""Fixed Linux Landlock probe on disposable fixtures; not a candidate sandbox."""
import ctypes
import errno
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile


def child(root):
    result = {'abi': 0, 'outside_read_denied': False, 'outside_write_denied': False,
              'outside_create_denied': False, 'scratch_read_write': False, 'abi_query_errno': None}
    if sys.platform != 'linux' or platform.machine() not in ('x86_64', 'aarch64'):
        return result
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    abi = libc.syscall(444, None, 0, 1)
    if abi < 0:
        result['abi_query_errno'] = ctypes.get_errno()
        return result
    if abi < 3:
        result['abi'] = abi
        return result
    result['abi'] = abi
    # ABI 3 filesystem rights: execute through truncate; no device creation granted.
    rights = (1 << 15) - 1
    scratch_rights = (1 << 1) | (1 << 2) | (1 << 3) | (1 << 5) | (1 << 7) | (1 << 8) | (1 << 14)
    attr = ctypes.c_uint64(rights)
    fd = libc.syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
    if fd < 0:
        return result
    class Rule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [('access', ctypes.c_uint64), ('parent', ctypes.c_int32)]
    try:
        scratch = root/'scratch'
        parent = os.open(scratch, os.O_PATH | os.O_CLOEXEC)
        try:
            rule = Rule(scratch_rights, parent)
            if libc.syscall(445, fd, 1, ctypes.byref(rule), 0) != 0:
                return result
        finally:
            os.close(parent)
        if libc.prctl(38, 1, 0, 0, 0) or libc.syscall(446, fd, 0):
            return result
    finally:
        os.close(fd)
    def denied(path, flags):
        try:
            f = os.open(path, flags, 0o600)
        except OSError as exc:
            return exc.errno == errno.EACCES
        os.close(f)
        return False
    result['outside_read_denied'] = denied(root/'sentinel', os.O_RDONLY)
    result['outside_write_denied'] = denied(root/'sentinel', os.O_WRONLY | os.O_TRUNC)
    result['outside_create_denied'] = denied(root/'new', os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    try:
        p = scratch/'test'
        p.write_bytes(b'fixture')
        result['scratch_read_write'] = p.read_bytes() == b'fixture'
    except OSError:
        pass
    return result


def probe():
    report = {'candidate_executed': False, 'sandbox_qualified': False, 'filesystem': {}}
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root/'scratch').mkdir()
        (root/'sentinel').write_bytes(b'outside fixture')
        try:
            run = subprocess.run([sys.executable, '-I', str(Path(__file__).resolve()), '--child', name],
                                 capture_output=True, timeout=5, check=True)
            report['filesystem'] = json.loads(run.stdout)
            report['sentinel_unchanged'] = (root/'sentinel').read_bytes() == b'outside fixture'
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return report


if __name__ == '__main__':
    print(json.dumps(child(Path(sys.argv[2])) if len(sys.argv) == 3 and sys.argv[1] == '--child'
                     else probe(), sort_keys=True))
