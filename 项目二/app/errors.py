"""统一错误类型与响应格式。

所有接口返回 {"code": int, "message": str, "data": any}，
错误时 code 与 HTTP 状态码一致，message 给出可读原因。
"""

from __future__ import annotations


class ApiError(Exception):
    """业务异常：由服务层抛出，路由层统一转换为 JSON 响应。"""

    def __init__(self, message: str, status_code: int = 400, data=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.data = data


class NotFoundError(ApiError):
    def __init__(self, message: str = "资源不存在", data=None):
        super().__init__(message, 404, data)


class ForbiddenError(ApiError):
    def __init__(self, message: str = "没有权限执行该操作", data=None):
        super().__init__(message, 403, data)


class ConflictError(ApiError):
    def __init__(self, message: str = "数据冲突", data=None):
        super().__init__(message, 409, data)


class ValidationError(ApiError):
    def __init__(self, message: str = "参数校验失败", data=None):
        super().__init__(message, 422, data)


def ok(data=None, message: str = "success", code: int = 200):
    """成功响应体；创建类接口用 code=201 与 HTTP 状态码保持一致。"""
    return {"code": code, "message": message, "data": data}


def fail(message: str, status_code: int = 400, data=None):
    return {"code": status_code, "message": message, "data": data}
