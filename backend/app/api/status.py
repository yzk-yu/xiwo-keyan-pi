"""任务状态查询接口

GET /api/v1/status/{task_id}
返回任务当前进度和结果
"""
from fastapi import APIRouter, HTTPException
from app.utils.task_store import get_task

router = APIRouter()


@router.get("/status/{task_id}")
def get_status(task_id: str):
    """查询任务状态"""
    task = get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    return task
