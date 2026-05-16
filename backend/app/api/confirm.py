"""用户确认接口

POST /api/v1/confirm/{task_id}
接收老师编辑后的数据,通知 pipeline 继续处理
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any
from app.utils.task_store import (
    get_task,
    submit_confirmation,
    is_awaiting_confirmation,
)

router = APIRouter()


class ConfirmRequest(BaseModel):
    confirmed_data: dict


@router.post("/confirm/{task_id}")
async def confirm(task_id: str, req: ConfirmRequest):
    """提交用户编辑后的数据,继续 pipeline"""

    task = get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")

    if not is_awaiting_confirmation(task_id):
        raise HTTPException(
            400,
            f"任务当前不在等待确认状态 (当前: {task.get('status')})"
        )

    success = submit_confirmation(task_id, req.confirmed_data)

    if not success:
        raise HTTPException(500, "提交失败")

    return {
        "task_id": task_id,
        "status": "processing",
        "message": "已确认,继续处理"
    }


@router.post("/confirm/{task_id}/skip")
async def skip_confirmation(task_id: str):
    """跳过确认,使用 AI 原始结果"""

    task = get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")

    if not is_awaiting_confirmation(task_id):
        raise HTTPException(400, "任务当前不在等待确认状态")

    # 用原始 editable_data 作为 confirmed_data
    editable = task.get("editable_data", {})
    success = submit_confirmation(task_id, editable)

    if not success:
        raise HTTPException(500, "提交失败")

    return {
        "task_id": task_id,
        "status": "processing",
        "message": "已跳过确认,使用 AI 原始结果"
    }
