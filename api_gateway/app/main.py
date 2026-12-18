import os
import httpx
from fastapi import FastAPI, Request, Response, HTTPException

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8001")
PRODUCT_URL = os.getenv("PRODUCT_URL", "http://localhost:8002")
ORDER_URL = os.getenv("ORDER_URL", "http://localhost:8003")
app = FastAPI(title="E-Commerce API Gateway", version="1.0.0")

@app.get("/health")
def health(): return {"service": "gateway", "status": "ok"}

async def proxy(request: Request, base_url: str, path: str):
    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
    body = await request.body()
    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in {"host", "content-length", "connection"}}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            upstream = await client.request(request.method, url, params=request.query_params,
                                            content=body, headers=headers)
        excluded = {"content-encoding", "transfer-encoding", "connection", "content-length"}
        response_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in excluded}
        return Response(content=upstream.content, status_code=upstream.status_code,
                        headers=response_headers, media_type=upstream.headers.get("content-type"))
    except httpx.HTTPError:
        raise HTTPException(503, "Upstream service unavailable")

@app.api_route("/auth/{path:path}", methods=["GET","POST","PUT","PATCH","DELETE"])
async def auth_proxy(path: str, request: Request): return await proxy(request, AUTH_URL, f"auth/{path}")

@app.api_route("/products{path:path}", methods=["GET","POST","PUT","PATCH","DELETE"])
async def products_proxy(path: str, request: Request): return await proxy(request, PRODUCT_URL, f"products{path}")

@app.api_route("/orders{path:path}", methods=["GET","POST","PUT","PATCH","DELETE"])
async def orders_proxy(path: str, request: Request): return await proxy(request, ORDER_URL, f"orders{path}")
