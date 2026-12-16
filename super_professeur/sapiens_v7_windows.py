"""Native Windows session mutex, with an injectable Win32 boundary for tests."""
from contextlib import contextmanager

MUTEX_NAME = r'Local\SUPER-PROFESSEUR-COMPUTE-V1'
WAIT_OBJECT_0, WAIT_ABANDONED, WAIT_TIMEOUT = 0, 0x80, 0x102


class WindowsLeaseError(RuntimeError):
    pass


def mutex_api():
    import ctypes
    from ctypes import wintypes as w
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateMutexW.argtypes = [w.LPVOID, w.BOOL, w.LPCWSTR]
    api.CreateMutexW.restype = w.HANDLE
    api.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    api.WaitForSingleObject.restype = w.DWORD
    api.ReleaseMutex.argtypes = [w.HANDLE]
    api.ReleaseMutex.restype = w.BOOL
    api.CloseHandle.argtypes = [w.HANDLE]
    api.CloseHandle.restype = w.BOOL
    return api


@contextmanager
def windows_lease(api=None):
    api = mutex_api() if api is None else api
    handle = api.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        raise WindowsLeaseError('Compute mutex unavailable')
    acquired = False
    try:
        result = api.WaitForSingleObject(handle, 0)
        if result not in (WAIT_OBJECT_0, WAIT_ABANDONED):
            raise WindowsLeaseError('Compute mutex busy or unavailable')
        acquired = True
        yield
    finally:
        try:
            if acquired and not api.ReleaseMutex(handle):
                raise WindowsLeaseError('Compute mutex release failed')
        finally:
            api.CloseHandle(handle)


def windows_available_ram():
    """Available physical RAM, not a process/job-object memory guarantee."""
    import ctypes
    from ctypes import wintypes as w
    class Status(ctypes.Structure):
        _fields_ = [('length', w.DWORD), ('load', w.DWORD)] + [
            (n, ctypes.c_uint64) for n in ('total_phys', 'avail_phys', 'total_page',
                                          'avail_page', 'total_virtual', 'avail_virtual', 'extended')]
    try:
        status = Status()
        status.length = ctypes.sizeof(status)
        api = ctypes.WinDLL('kernel32', use_last_error=True)
        api.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(Status)]
        api.GlobalMemoryStatusEx.restype = w.BOOL
        if api.GlobalMemoryStatusEx(ctypes.byref(status)) and status.avail_phys <= status.total_phys:
            return int(status.avail_phys)
    except (OSError, AttributeError):
        pass
    return None
