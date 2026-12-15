"""Bound request bodies before application parsing, including actual ASGI chunks."""
import asyncio
from starlette.responses import JSONResponse

class BodyGuard:
    def __init__(self,app,maximum,timeout=10):
        self.app,self.maximum,self.timeout=app,maximum,timeout
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            await self.app(scope,receive,send);return
        lengths=[v for k,v in scope.get("headers",[]) if k.lower()==b"content-length"]
        async def reject(status,detail):
            await JSONResponse({"detail":detail},status_code=status,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY"})(scope,receive,send)
        headers=scope.get("headers",[])
        if sum(k.lower()==b"authorization" for k,v in headers)>1:
            await reject(400,"Ambiguous authorization");return
        if lengths and any(k.lower()==b"transfer-encoding" for k,v in headers):
            await reject(400,"Ambiguous body framing");return
        if len(lengths)>1 or (lengths and (not lengths[0].isdigit() or len(lengths[0])>10)):
            await reject(400,"Invalid Content-Length");return
        expected=int(lengths[0]) if lengths else None
        if expected is not None and expected>self.maximum:
            await reject(413,"Request too large");return
        if expected is None and scope.get("method") in ("POST","PUT","PATCH"):
            await reject(411,"Content-Length required");return
        body=bytearray()
        deadline=asyncio.get_running_loop().time()+self.timeout
        while True:
            remaining=deadline-asyncio.get_running_loop().time()
            if remaining<=0:
                await reject(408,"Request body timeout");return
            try:
                msg=await asyncio.wait_for(receive(),remaining)
            except TimeoutError:
                await reject(408,"Request body timeout");return
            if msg["type"]=="http.disconnect":return
            if msg["type"]!="http.request":
                await reject(400,"Invalid request body");return
            part=msg.get("body",b"")
            if len(body)+len(part)>self.maximum:
                await reject(413,"Request too large");return
            body.extend(part)
            if not msg.get("more_body",False):break
        if expected is not None and len(body)!=expected:
            await reject(400,"Content-Length mismatch");return
        first=True
        async def replay():
            nonlocal first
            if first:
                first=False
                return {"type":"http.request","body":bytes(body),"more_body":False}
            return await receive()
        await self.app(scope,replay,send)
