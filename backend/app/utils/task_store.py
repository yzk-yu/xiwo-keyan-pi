"""任务状态存储 (内存字典版)

支持:
- 普通任务状态(pending/processing/completed/failed)
- 暂停-确认机制(awaiting_confirmation)
- 老师编辑后的数据存储
- 暂停时的事件通知机制(让 pipeline 等待)
"""
import threading

_tasks = {}
# 每个任务对应一个 Event,pipeline 暂停时 wait,前端确认后 set
_confirm_events = {}


def create_task(task_id, data):
    _tasks[task_id] = {"task_id": task_id, **data}


def get_task(task_id):
    return _tasks.get(task_id)


def update_task(task_id, **kwargs):
    if task_id in _tasks:
        _tasks[task_id].update(kwargs)


def all_tasks():
    return _tasks


# ========== 暂停-确认机制 ==========

def request_confirmation(task_id, editable_data):
    """pipeline 暂停,等待用户确认
    
    参数:
        task_id: 任务 ID
        editable_data: 需要用户编辑/确认的数据(知识点列表等)
    
    返回:
        confirmed_data: 用户确认后的数据(可能被编辑过)
                       如果用户跳过,返回原始 editable_data
    """
    if task_id not in _tasks:
        return editable_data

    # 设置任务状态为待确认
    update_task(
        task_id,
        status="awaiting_confirmation",
        stage="confirmation",
        message="等待您审核知识点",
        editable_data=editable_data,
    )

    # 创建 Event 等待
    event = threading.Event()
    _confirm_events[task_id] = event

    # 等待用户确认(最多 30 分钟,防止永远卡住)
    confirmed = event.wait(timeout=1800)

    if not confirmed:
        # 超时,使用原始数据继续
        update_task(task_id, message="确认超时,使用原始数据继续")
        return editable_data

    # 取回用户确认后的数据
    task = get_task(task_id)
    confirmed_data = task.get("confirmed_data") or editable_data

    # 清理
    _confirm_events.pop(task_id, None)

    return confirmed_data


def submit_confirmation(task_id, confirmed_data):
    """用户提交确认后的数据,通知 pipeline 继续
    
    参数:
        task_id: 任务 ID
        confirmed_data: 用户编辑后的数据
    
    返回:
        True 成功 / False 失败(任务不存在或不在等待状态)
    """
    if task_id not in _tasks:
        return False

    task = _tasks[task_id]
    if task.get("status") != "awaiting_confirmation":
        return False

    # 存入确认后的数据
    update_task(
        task_id,
        confirmed_data=confirmed_data,
        status="processing",
        message="已确认,继续处理...",
    )

    # 通知 pipeline 继续
    event = _confirm_events.get(task_id)
    if event:
        event.set()

    return True


def is_awaiting_confirmation(task_id):
    task = get_task(task_id)
    return task and task.get("status") == "awaiting_confirmation"
