"""FastAPI 入口"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="希沃课研 π API", version="0.1.0")

# CORS - 允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件 - 让前端能访问生成的图片视频
storage_dir = Path("storage")
storage_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory="storage"), name="static")


@app.get("/")
def root():
    return {
        "name": "希沃课研 π Backend",
        "version": "0.1.0",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "ok"}


# 注册各模块路由
from app.api import upload, status, confirm
app.include_router(upload.router, prefix="/api/v1", tags=["upload"])
app.include_router(status.router, prefix="/api/v1", tags=["status"])
app.include_router(confirm.router, prefix="/api/v1", tags=["confirm"])
