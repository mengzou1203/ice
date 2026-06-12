"""后台管理：仪表盘 / 商品管理 / 订单核销 / 会员管理 / 套餐管理。

核心：确认收款（confirm）——把线下付款记到账上：
- 商品单：标记 paid、扣库存。
- 会员单：标记 paid、给用户开通/续费 VIP、写流水。
"""
from flask import (Blueprint, flash, redirect, render_template, request,
                   url_for)

from db import execute, get_db, now_str, query, today_str
from helpers import add_days, admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
@admin_required
def _guard():
    """整个后台都需要管理员权限。"""
    pass


# ---------- 仪表盘 ----------
@bp.route("/")
def dashboard():
    today = today_str()
    stats = {
        "today_paid": query(
            "SELECT COUNT(*) c FROM orders WHERE status='paid' AND substr(paid_at,1,10)=?",
            (today,), one=True)["c"],
        "today_revenue": query(
            "SELECT COALESCE(SUM(total),0) s FROM orders WHERE status='paid' AND substr(paid_at,1,10)=?",
            (today,), one=True)["s"],
        "pending": query(
            "SELECT COUNT(*) c FROM orders WHERE status='pending'", one=True)["c"],
        "members": query(
            "SELECT COUNT(*) c FROM users WHERE is_vip=1 AND vip_expire>=?",
            (today,), one=True)["c"],
        "products": query(
            "SELECT COUNT(*) c FROM products WHERE is_active=1", one=True)["c"],
    }
    recent = query(
        "SELECT o.*, u.phone, u.name FROM orders o JOIN users u ON u.id=o.user_id"
        " ORDER BY o.id DESC LIMIT 10")
    return render_template("admin/dashboard.html", stats=stats, recent=recent)


# ---------- 订单管理 / 核销 ----------
@bp.route("/orders")
def orders():
    status = request.args.get("status", "")
    code = request.args.get("code", "").strip()
    sql = ("SELECT o.*, u.phone, u.name FROM orders o JOIN users u ON u.id=o.user_id")
    conds, args = [], []
    if status:
        conds.append("o.status=?")
        args.append(status)
    if code:
        conds.append("o.pickup_code=?")
        args.append(code)
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY o.id DESC LIMIT 200"
    rows = query(sql, args)
    return render_template("admin/orders.html", orders=rows, status=status, code=code)


@bp.route("/order/<int:oid>")
def order_detail(oid):
    o = query("SELECT o.*, u.phone, u.name FROM orders o JOIN users u ON u.id=o.user_id"
              " WHERE o.id=?", (oid,), one=True)
    if o is None:
        flash("订单不存在", "error")
        return redirect(url_for("admin.orders"))
    items = query("SELECT * FROM order_items WHERE order_id=?", (oid,))
    plan = None
    if o["type"] == "vip" and o["plan_id"]:
        plan = query("SELECT * FROM vip_plans WHERE id=?", (o["plan_id"],), one=True)
    return render_template("admin/order_detail.html", o=o, items=items, plan=plan)


@bp.route("/order/<int:oid>/confirm", methods=["POST"])
def order_confirm(oid):
    """确认收款：线下付款 → 记账完成。"""
    db = get_db()
    o = query("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    if o is None:
        flash("订单不存在", "error")
        return redirect(url_for("admin.orders"))
    if o["status"] != "pending":
        flash("该订单不是待付款状态，无法确认", "warn")
        return redirect(url_for("admin.order_detail", oid=oid))

    ts = now_str()
    if o["type"] == "goods":
        # 扣库存（库存为 -1 表示不限量，不扣）
        items = query("SELECT * FROM order_items WHERE order_id=?", (oid,))
        for it in items:
            if it["product_id"] is None:
                continue
            p = query("SELECT * FROM products WHERE id=?", (it["product_id"],), one=True)
            if p and p["stock"] >= 0:
                new_stock = max(0, p["stock"] - it["qty"])
                db.execute("UPDATE products SET stock=? WHERE id=?", (new_stock, p["id"]))
        db.execute("UPDATE orders SET status='paid', paid_at=? WHERE id=?", (ts, oid))
        db.commit()
        flash("已确认收款，库存已扣减。", "ok")

    elif o["type"] == "vip":
        _activate_vip(db, o, ts)
        db.execute("UPDATE orders SET status='paid', paid_at=? WHERE id=?", (ts, oid))
        db.commit()
        flash("已确认收款并开通会员。", "ok")

    return redirect(url_for("admin.order_detail", oid=oid))


def _activate_vip(db, order, ts):
    """给下单用户开通/续费 VIP：未过期则在原到期日上叠加，否则从今天起算。"""
    plan = query("SELECT * FROM vip_plans WHERE id=?", (order["plan_id"],), one=True)
    user = query("SELECT * FROM users WHERE id=?", (order["user_id"],), one=True)
    today = today_str()
    base = user["vip_expire"] if (user["vip_expire"] and user["vip_expire"] >= today) else today
    new_expire = add_days(base, plan["duration_days"])
    db.execute("UPDATE users SET is_vip=1, vip_expire=? WHERE id=?",
               (new_expire, user["id"]))
    db.execute(
        "INSERT INTO vip_records (user_id, plan_id, amount, start_date, end_date, created_at)"
        " VALUES (?,?,?,?,?,?)",
        (user["id"], plan["id"], order["total"], today, new_expire, ts))


@bp.route("/order/<int:oid>/cancel", methods=["POST"])
def order_cancel(oid):
    o = query("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    if o and o["status"] == "pending":
        execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
        flash("订单已取消", "ok")
    else:
        flash("该订单无法取消", "warn")
    return redirect(url_for("admin.order_detail", oid=oid))


# ---------- 商品管理 ----------
@bp.route("/products")
def products():
    rows = query("SELECT * FROM products ORDER BY is_active DESC, category, id")
    return render_template("admin/products.html", items=rows)


@bp.route("/product/new", methods=["GET", "POST"])
def product_new():
    if request.method == "POST":
        _save_product_from_form(None)
        flash("商品已添加", "ok")
        return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", p=None)


@bp.route("/product/<int:pid>/edit", methods=["GET", "POST"])
def product_edit(pid):
    p = query("SELECT * FROM products WHERE id=?", (pid,), one=True)
    if p is None:
        flash("商品不存在", "error")
        return redirect(url_for("admin.products"))
    if request.method == "POST":
        _save_product_from_form(pid)
        flash("商品已更新", "ok")
        return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", p=p)


def _save_product_from_form(pid):
    f = request.form
    name = f.get("name", "").strip()
    category = f.get("category", "其他")
    price = float(f.get("price", 0) or 0)
    vip_price = float(f.get("vip_price", 0) or 0)
    stock = int(f.get("stock", 0) or 0)
    emoji = f.get("emoji", "🛒").strip() or "🛒"
    description = f.get("description", "").strip()
    is_active = 1 if f.get("is_active") else 0
    if pid is None:
        execute(
            "INSERT INTO products (name, category, price, vip_price, stock, emoji, description, is_active, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (name, category, price, vip_price, stock, emoji, description, is_active, now_str()))
    else:
        execute(
            "UPDATE products SET name=?, category=?, price=?, vip_price=?, stock=?, emoji=?, description=?, is_active=? WHERE id=?",
            (name, category, price, vip_price, stock, emoji, description, is_active, pid))


@bp.route("/product/<int:pid>/toggle", methods=["POST"])
def product_toggle(pid):
    p = query("SELECT * FROM products WHERE id=?", (pid,), one=True)
    if p:
        execute("UPDATE products SET is_active=? WHERE id=?",
                (0 if p["is_active"] else 1, pid))
        flash("已切换上/下架状态", "ok")
    return redirect(url_for("admin.products"))


# ---------- 会员管理 ----------
@bp.route("/members")
def members():
    today = today_str()
    rows = query(
        "SELECT * FROM users WHERE is_admin=0 ORDER BY is_vip DESC, id DESC")
    return render_template("admin/members.html", members=rows, today=today)


@bp.route("/member/<int:uid>")
def member_detail(uid):
    u = query("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if u is None:
        flash("用户不存在", "error")
        return redirect(url_for("admin.members"))
    orders = query("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (uid,))
    records = query(
        "SELECT vr.*, vp.name plan_name FROM vip_records vr"
        " LEFT JOIN vip_plans vp ON vp.id=vr.plan_id WHERE vr.user_id=? ORDER BY vr.id DESC",
        (uid,))
    return render_template("admin/member_detail.html", u=u, orders=orders,
                           records=records, today=today_str())


@bp.route("/member/<int:uid>/extend", methods=["POST"])
def member_extend(uid):
    """手动延长会员（天数可正可负）。"""
    days = int(request.form.get("days", 0) or 0)
    u = query("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if u is None:
        flash("用户不存在", "error")
        return redirect(url_for("admin.members"))
    today = today_str()
    base = u["vip_expire"] if (u["vip_expire"] and u["vip_expire"] >= today) else today
    new_expire = add_days(base, days)
    is_vip = 1 if new_expire >= today else 0
    execute("UPDATE users SET is_vip=?, vip_expire=? WHERE id=?",
            (is_vip, new_expire, uid))
    flash(f"已调整会员到期日为 {new_expire}", "ok")
    return redirect(url_for("admin.member_detail", uid=uid))


# ---------- VIP 套餐管理 ----------
@bp.route("/vip-plans")
def vip_plans():
    rows = query("SELECT * FROM vip_plans ORDER BY duration_days")
    return render_template("admin/vip_plans.html", plans=rows)


@bp.route("/vip-plan/new", methods=["GET", "POST"])
def vip_plan_new():
    if request.method == "POST":
        _save_plan_from_form(None)
        flash("套餐已添加", "ok")
        return redirect(url_for("admin.vip_plans"))
    return render_template("admin/vip_plan_form.html", plan=None)


@bp.route("/vip-plan/<int:plan_id>/edit", methods=["GET", "POST"])
def vip_plan_edit(plan_id):
    plan = query("SELECT * FROM vip_plans WHERE id=?", (plan_id,), one=True)
    if plan is None:
        flash("套餐不存在", "error")
        return redirect(url_for("admin.vip_plans"))
    if request.method == "POST":
        _save_plan_from_form(plan_id)
        flash("套餐已更新", "ok")
        return redirect(url_for("admin.vip_plans"))
    return render_template("admin/vip_plan_form.html", plan=plan)


def _save_plan_from_form(plan_id):
    f = request.form
    name = f.get("name", "").strip()
    price = float(f.get("price", 0) or 0)
    days = int(f.get("duration_days", 0) or 0)
    desc = f.get("description", "").strip()
    is_active = 1 if f.get("is_active") else 0
    if plan_id is None:
        execute(
            "INSERT INTO vip_plans (name, price, duration_days, description, is_active, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (name, price, days, desc, is_active, now_str()))
    else:
        execute(
            "UPDATE vip_plans SET name=?, price=?, duration_days=?, description=?, is_active=? WHERE id=?",
            (name, price, days, desc, is_active, plan_id))
