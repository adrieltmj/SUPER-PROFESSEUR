"""Measured trusted Linux probes only; never execute model-supplied programs."""
import ctypes
import errno
import json
import os
import shutil
import socket
import subprocess
import sys

NAMESPACES = ('user', 'mnt', 'pid', 'net', 'ipc', 'uts')


def namespaces():
    return {k: os.readlink('/proc/self/ns/'+k) for k in NAMESPACES}


def seccomp_probe():
    """Irreversible controls applied only in a dedicated disposable child."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0 or libc.prctl(39, 0, 0, 0, 0) != 1:
        return False
    try:
        lib = ctypes.CDLL('libseccomp.so.2', use_errno=True)
    except OSError:
        return False
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000)  # allow except the one test syscall
    if not ctx:
        return False
    try:
        nr = lib.seccomp_syscall_resolve_name(b'socket')
        if nr < 0 or lib.seccomp_rule_add(ctx, 0x00050000 | errno.EACCES, nr, 0) or lib.seccomp_load(ctx):
            return False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM):
                return False
        except OSError as exc:
            return exc.errno == errno.EACCES
    finally:
        lib.seccomp_release(ctx)


def child():
    result = {'namespaces': namespaces(), 'interfaces': sorted(name for _, name in socket.if_nameindex())}
    result['seccomp_socket_denied'] = seccomp_probe()
    return result


def probe():
    result = {'namespace_separation': {}, 'only_loopback': False, 'seccomp_socket_denied': False,
              'private_proc_mount': False, 'sandbox_qualified': False, 'candidate_executed': False}
    binary = shutil.which('unshare')
    if sys.platform != 'linux' or not binary:
        return result
    flags = [binary, '--user', '--map-root-user', '--mount', '--pid', '--fork', '--net', '--ipc', '--uts']
    try:
        before = namespaces()
        run = subprocess.run(flags+[sys.executable, '-I', os.path.abspath(__file__), '--child'],
                             capture_output=True, timeout=10, check=True)
        data = json.loads(run.stdout)
        result['namespace_separation'] = {k: before[k] != data['namespaces'][k] for k in NAMESPACES}
        result['only_loopback'] = data['interfaces'] == ['lo']
        result['seccomp_socket_denied'] = data['seccomp_socket_denied'] is True
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    try:
        run = subprocess.run(flags+['--mount-proc', '/bin/true'], capture_output=True, timeout=10)
        result['private_proc_mount'] = run.returncode == 0
    except (OSError, subprocess.SubprocessError):
        pass
    return result


if __name__ == '__main__':
    print(json.dumps(child() if sys.argv[1:] == ['--child'] else probe(), sort_keys=True))
