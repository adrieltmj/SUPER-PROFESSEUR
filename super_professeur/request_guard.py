"""Bounded HTTP request bodies at the ASGI boundary, before route processing."""
from starlette.responses import JSONResponse


class RequestBodyGuard:
    def __init__(self, app, max_bytes):
        if type(max_bytes) is not int or not 1 <= max_bytes <= 1048576:
            raise ValueError('Invalid request bound')
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)

        async def reject(status, detail):
            response = JSONResponse({'detail': detail}, status_code=status, headers={
                'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                'X-Frame-Options': 'DENY'})
            await response(scope, receive, send)

        lengths = [v for k, v in scope['headers'] if k.lower() == b'content-length']
        if len(lengths) > 1:
            return await reject(400, 'Ambiguous Content-Length')
        if lengths:
            raw = lengths[0]
            if not 1 <= len(raw) <= 10 or not raw.isdigit():
                return await reject(400, 'Invalid Content-Length')
            declared = int(raw)
            if declared > self.max_bytes:
                return await reject(413, 'Request too large')
        else:
            if scope['method'] in ('POST', 'PUT', 'PATCH'):
                return await reject(411, 'Content-Length required')
            declared = 0

        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            if message['type'] != 'http.request':
                return await reject(400, 'Invalid request message')
            chunk = message.get('body', b'')
            size = len(body) + len(chunk)
            if size > self.max_bytes:
                return await reject(413, 'Request too large')
            if size > declared:
                return await reject(400, 'Content-Length mismatch')
            body.extend(chunk)
            if not message.get('more_body', False):
                break
        if len(body) != declared:
            return await reject(400, 'Content-Length mismatch')
        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()

        return await self.app(scope, replay, send)
