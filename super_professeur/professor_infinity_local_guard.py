"""Release candidate: reject browser requests outside the local origin.

This is defense in depth against cross-origin browser requests and DNS
rebinding, not authentication against software on the same machine.
Only the portable loopback launcher installs this middleware.
"""
from starlette.responses import JSONResponse

class LocalOriginGuard:
    def __init__(self, app, *, port):
        if type(port) is not int or not 1024 <= port <= 65535:
            raise ValueError("Invalid local port")
        self.app = app
        self.host = f"127.0.0.1:{port}".encode("ascii")
        self.origin = b"http://" + self.host

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = scope.get("headers", [])
        def values(name):
            return [v for k,v in headers if k.lower()==name]
        hosts = values(b"host")
        origins = values(b"origin")
        sites = values(b"sec-fetch-site")
        if hosts != [self.host]:
            response=JSONResponse({"detail":"Invalid local host"},status_code=400,
                                  headers={"Cache-Control":"no-store"})
            return await response(scope,receive,send)
        if (origins and origins != [self.origin]) or (
            sites and (len(sites)!=1 or sites[0] not in (b"same-origin",b"none"))
        ):
            response=JSONResponse({"detail":"Cross-origin request refused"},status_code=403,
                                  headers={"Cache-Control":"no-store"})
            return await response(scope,receive,send)
        return await self.app(scope,receive,send)
