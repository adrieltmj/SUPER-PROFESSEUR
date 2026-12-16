"""Per-worker bounded admission before reading bodies; no queued requests."""
from collections import Counter
from ipaddress import ip_address
from starlette.responses import JSONResponse
from .sapiens_v7_security import RequestGuard
from .sapiens_v7_titan_host import CachedProfile


class AdmissionGuard:
    def __init__(self, app, max_bytes=16384, profiles=None):
        self.app = RequestGuard(app, max_bytes=max_bytes)
        self.profiles = profiles if profiles is not None else CachedProfile()
        self.active = 0
        self.peers = Counter()

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)

        async def reject(status, detail):
            headers = {'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff',
                       'X-Frame-Options':'DENY', 'Referrer-Policy':'no-referrer'}
            if status == 503:
                headers['Retry-After'] = '2'
            await JSONResponse({'detail':detail}, status_code=status, headers=headers)(scope, receive, send)

        headers = scope.get('headers', [])
        if len(headers) > 100 or sum(len(k)+len(v) for k,v in headers) > 16384:
            return await reject(431, 'Request headers too large')
        if len(scope.get('query_string', b'')) > 4096 or len(scope.get('path','')) > 2048:
            return await reject(414, 'Request target too large')
        if sum(k.lower() == b'authorization' for k,v in headers) > 1:
            return await reject(400, 'Ambiguous authorization')
        try:
            addr = ip_address(scope['client'][0])
            peer = str(getattr(addr, 'ipv4_mapped', None) or addr)
        except (ValueError, TypeError, KeyError, IndexError):
            peer = 'unknown'
        p = self.profiles()
        # Atomic within the ASGI worker event loop: no await before reservation.
        if self.active >= p.concurrent or self.peers[peer] >= p.per_peer:
            return await reject(503, 'Local capacity busy')
        self.active += 1
        self.peers[peer] += 1
        try:
            await self.app(scope, receive, send)
        finally:
            self.active -= 1
            self.peers[peer] -= 1
            if not self.peers[peer]:
                del self.peers[peer]
