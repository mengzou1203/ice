"""通用助手：登录态、权限装饰器、价格与会员判断、核销码生成。"""
import functools
import random
from datetime import datetime

from flask import flash, g, redirect, session, url_for

from db import query, today_str


def load_logged_in_user():
    """根据 session 中的 user_id 载入当前用户到 g.user。"""
    uid = session.get("user_id")
    g.user = query("SELECT * FROM users WHERE id=?", (uid,), one=True) if uid else None


def login_required(view):
    """需要登录，否则跳登录页。"""
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            flash("请先登录", "warn")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    """需要管理员权限。"""
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        user = g.get("user")
        if user is None:
            flash("请先登录管理员账号", "warn")
            return redirect(url_for("auth.login"))
        if not user["is_admin"]:
            flash("无权限访问后台", "error")
            return redirect(url_for("shop.home"))
        return view(*args, **kwargs)
    return wrapped


def is_vip_active(user):
    """用户当前是否为有效会员（未过期）。"""
    if user is None or not user["is_vip"]:
        return False
    if not user["vip_expire"]:
        return False
    return user["vip_expire"] >= today_str()


def price_for(product, user):
    """根据用户是否会员返回应付单价。"""
    return product["vip_price"] if is_vip_active(user) else product["price"]


def gen_pickup_code():
    """生成 6 位数字核销码。"""
    return "".join(random.choices("0123456789", k=6))


def add_days(date_str, days):
    """'YYYY-MM-DD' 加天数。"""
    d = datetime.strptime(date_str, "%Y-%m-%d")
    from datetime import timedelta
    return (d + timedelta(days=days)).strftime("%Y-%m-%d")
