"""Shared, fail-closed local compute lease; cooperating children only."""
from contextlib import contextmanager
import os
from pathlib import Path
import stat
import tempfile


class HostLeaseUnavailable(RuntimeError):
    pass


def default_directory():
    if os.name != 'posix':
        raise HostLeaseUnavailable('Host coordination unsupported')
    # Same OS user and same temporary filesystem namespace are required.
    return Path(tempfile.gettempdir()) / f'sp-compute-{os.getuid()}'


@contextmanager
def host_lease(directory=None):
    """One exclusive, nonblocking slot; OS releases lock when owner exits."""
    from .sapiens_v7_mobile import require_thermal_admission
    if os.name == 'nt':
        from .sapiens_v7_windows import windows_lease, WindowsLeaseError
        if directory is not None:
            raise HostLeaseUnavailable('Custom Windows lock directory unsupported')
        try:
            with windows_lease():
                require_thermal_admission()
                yield
        except (OSError, WindowsLeaseError) as exc:
            raise HostLeaseUnavailable('Host compute reservation unavailable') from exc
        return
    if os.name != 'posix':
        raise HostLeaseUnavailable('Host coordination unsupported')
    import fcntl
    root = Path(directory) if directory is not None else default_directory()
    dfd = fd = None
    try:
        try:
            root.mkdir(mode=0o700)
        except FileExistsError:
            pass
        dfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(dfd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise HostLeaseUnavailable('Unsafe compute lock directory')
        fd = os.open('compute.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                     0o600, dir_fd=dfd)
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
            raise HostLeaseUnavailable('Unsafe compute lock file')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (OSError, AttributeError, HostLeaseUnavailable) as exc:
        if fd is not None:
            os.close(fd)
        if dfd is not None:
            os.close(dfd)
        raise HostLeaseUnavailable('Host compute reservation unavailable') from exc
    try:
        if directory is None:
            require_thermal_admission()
        yield
    finally:
        # Never unlink the lock inode: another process could hold it.
        os.close(fd)
        os.close(dfd)
