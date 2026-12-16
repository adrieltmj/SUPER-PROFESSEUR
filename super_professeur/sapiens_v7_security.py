"""Bound actual ASGI request bodies before dispatch; preserve studio CSP."""
import asyncio
from starlette.responses import JSONResponse


class RequestGuard:
    def __init__(self, app, max_bytes=16384, timeout=15):
        if type(max_bytes) is not int or not 1024 <= max_bytes <= 1048576:
            raise ValueError('invalid body limit')
        self.app, self.max_bytes, self.timeout = app, max_bytes, timeout

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)

        async def protected_send(message):
            if message['type'] == 'http.response.start':
                headers = list(message.get('headers', []))
                protections = {b'cache-control': b'no-store', b'x-content-type-options': b'nosniff',
                               b'x-frame-options': b'DENY', b'referrer-policy': b'no-referrer'}
                message = dict(message, headers=[(k,v) for k,v in headers if k.lower() not in protections]
                               + list(protections.items()))
            await send(message)

        async def reject(status, detail):
            await JSONResponse({'detail':detail}, status_code=status)(scope, receive, protected_send)

        lengths = [v for k,v in scope.get('headers', []) if k.lower() == b'content-length']
        encodings = [v for k,v in scope.get('headers', []) if k.lower() == b'transfer-encoding']
        if len(lengths)>1 or (lengths and encodings):
            return await reject(400, 'Ambiguous request framing')
        expected = None
        if lengths:
            raw = lengths[0]
            if not raw.isdigit() or len(raw)>10:
                return await reject(400, 'Invalid Content-Length')
            expected = int(raw)
            if expected>self.max_bytes:
                return await reject(413, 'Request too large')
        elif scope['method'] in ('POST','PUT','PATCH'):
            return await reject(411, 'Content-Length required')

        body = bytearray()
        try:
            async with asyncio.timeout(self.timeout):
                for _ in range(1024):
                    message = await receive()
                    if message['type']=='http.disconnect':
                        return
                    if message['type']!='http.request':
                        return await reject(400, 'Invalid request body')
                    chunk = message.get('body', b'')
                    if len(chunk)>self.max_bytes-len(body):
                        return await reject(413, 'Request too large')
                    body.extend(chunk)
                    if not message.get('more_body', False):
                        break
                else:
                    return await reject(413, 'Too many body chunks')
        except TimeoutError:
            return await reject(408, 'Request timeout')
        if expected is not None and expected!=len(body):
            return await reject(400, 'Content-Length mismatch')
        pending = True

        async def replay():
            nonlocal pending
            if pending:
                pending = False
                return {'type':'http.request','body':bytes(body),'more_body':False}
            return await receive()

        await self.app(scope, replay, protected_send)


async def redacted_validation_error(request, exc):
    """Do not echo credentials or scientific inputs in schema errors."""
    return JSONResponse({'detail':'Invalid request data'}, status_code=422)
