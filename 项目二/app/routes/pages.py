"""极简前端页面路由（服务端只渲染骨架，数据由页面 JS 调 API 获取）。"""

from __future__ import annotations

from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def index():
    return render_template("index.html")


@pages_bp.get("/login")
def login_page():
    return render_template("login.html")


@pages_bp.get("/work/<int:work_id>")
def work_page(work_id: int):
    return render_template("work.html", work_id=work_id)


@pages_bp.get("/ranking")
def ranking_page():
    return render_template("ranking.html")


@pages_bp.get("/lists")
def lists_page():
    return render_template("lists.html")


@pages_bp.get("/list/<int:list_id>")
def list_page(list_id: int):
    return render_template("list_detail.html", list_id=list_id)


@pages_bp.get("/u/<username>")
def profile_page(username: str):
    return render_template("profile.html", username=username)


@pages_bp.get("/feed")
def feed_page():
    return render_template("feed.html")
