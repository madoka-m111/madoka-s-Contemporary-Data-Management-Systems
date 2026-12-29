"""路由层通用工具。"""

from __future__ import annotations

from flask import request

from ..errors import ValidationError


def payload() -> dict:
    """读取 JSON 请求体；为空或不是对象时抛 422。"""
    data = request.get_json(silent=True)
    if data is None:
        data = request.form.to_dict() if request.form else {}
    if not isinstance(data, dict):
        raise ValidationError("请求体必须是 JSON 对象")
    return data


def int_arg(name: str, default: int, minimum: int = 1, maximum: int = 1000) -> int:
    raw = request.args.get(name)
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValidationError(f"参数 {name} 必须是整数")
    return max(minimum, min(maximum, value))


def bool_arg(name: str, default: bool = False) -> bool:
    raw = request.args.get(name)
    if raw is None:
        return default
    return raw.lower() in ("1", "true", "yes", "on")
