"""注册 / 登录 / 退出。"""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute, now_str, query

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.get("user"):
        return redirect(url_for("shop.home"))
    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        name = request.form.get("name", "").strip()
        password = request.form.get("password", "")
        password2 = request.form.get("password2", "")

        error = None
        if not phone or not password:
            error = "手机号和密码不能为空"
        elif len(password) < 4:
            error = "密码至少 4 位"
        elif password != password2:
            error = "两次输入的密码不一致"
        elif query("SELECT 1 FROM users WHERE phone=?", (phone,), one=True):
            error = "该手机号已注册，请直接登录"

        if error:
            flash(error, "error")
        else:
            uid = execute(
                "INSERT INTO users (phone, password_hash, name, created_at) VALUES (?,?,?,?)",
                (phone, generate_password_hash(password), name or phone, now_str()),
            )
            session.clear()
            session["user_id"] = uid
            flash("注册成功，欢迎！", "ok")
            return redirect(url_for("shop.home"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(url_for("shop.home"))
    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        user = query("SELECT * FROM users WHERE phone=?", (phone,), one=True)
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("手机号或密码错误", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            flash("登录成功", "ok")
            # 管理员登录后直接进后台
            if user["is_admin"]:
                return redirect(url_for("admin.dashboard"))
            return redirect(url_for("shop.home"))
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("已退出登录", "ok")
    return redirect(url_for("shop.home"))
