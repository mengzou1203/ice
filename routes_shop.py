"""顾客端：首页 / 商品 / 购物车 / 下单 / 我的订单 / VIP / 个人中心。"""
from flask import (Blueprint, flash, g, redirect, render_template, request,
                   session, url_for)

from db import execute, get_db, now_str, query, today_str
from helpers import (add_days, gen_pickup_code, is_vip_active, login_required,
                     price_for)

bp = Blueprint("shop", __name__)


# ---------- 首页 ----------
@bp.route("/home")
def home():
    featured = query(
        "SELECT * FROM products WHERE is_active=1 ORDER BY id LIMIT 6"
    )
    return render_template("home.html", featured=featured,
                           vip_active=is_vip_active(g.get("user")))


# ---------- 商品列表 ----------
@bp.route("/products")
def products():
    cat = request.args.get("cat", "")
    if cat:
        items = query(
            "SELECT * FROM products WHERE is_active=1 AND category=? ORDER BY id",
            (cat,))
    else:
        items = query("SELECT * FROM products WHERE is_active=1 ORDER BY category, id")
    return render_template("products.html", items=items, cat=cat,
                           vip_active=is_vip_active(g.get("user")))


@bp.route("/product/<int:pid>")
def product_detail(pid):
    p = query("SELECT * FROM products WHERE id=? AND is_active=1", (pid,), one=True)
    if p is None:
        flash("商品不存在或已下架", "error")
        return redirect(url_for("shop.products"))
    return render_template("product_detail.html", p=p,
                           unit_price=price_for(p, g.get("user")),
                           vip_active=is_vip_active(g.get("user")))


# ---------- 购物车（存 session） ----------
def _get_cart():
    return session.get("cart", {})


def _save_cart(cart):
    session["cart"] = cart
    session.modified = True


@bp.route("/cart/add/<int:pid>", methods=["POST"])
def cart_add(pid):
    p = query("SELECT * FROM products WHERE id=? AND is_active=1", (pid,), one=True)
    if p is None:
        flash("商品不存在或已下架", "error")
        return redirect(url_for("shop.products"))
    qty = max(1, int(request.form.get("qty", 1)))
    cart = _get_cart()
    cart[str(pid)] = cart.get(str(pid), 0) + qty
    _save_cart(cart)
    flash(f"已加入购物车：{p['name']} ×{qty}", "ok")
    # 留在原页或去购物车
    if request.form.get("buy_now"):
        return redirect(url_for("shop.cart"))
    return redirect(request.referrer or url_for("shop.products"))


def _cart_lines(cart, user):
    """把 session 购物车展开成带商品信息和小计的列表。"""
    lines, total = [], 0.0
    for pid_str, qty in cart.items():
        p = query("SELECT * FROM products WHERE id=?", (int(pid_str),), one=True)
        if p is None or not p["is_active"]:
            continue
        unit = price_for(p, user)
        subtotal = unit * qty
        total += subtotal
        lines.append({"product": p, "qty": qty, "unit": unit, "subtotal": subtotal})
    return lines, total


@bp.route("/cart")
def cart():
    lines, total = _cart_lines(_get_cart(), g.get("user"))
    return render_template("cart.html", lines=lines, total=total,
                           vip_active=is_vip_active(g.get("user")))


@bp.route("/cart/update", methods=["POST"])
def cart_update():
    """根据表单里的 qty_<pid> 批量更新数量；0 则删除。"""
    cart = {}
    for key, val in request.form.items():
        if key.startswith("qty_"):
            pid = key[4:]
            try:
                q = int(val)
            except ValueError:
                q = 0
            if q > 0:
                cart[pid] = q
    _save_cart(cart)
    flash("购物车已更新", "ok")
    return redirect(url_for("shop.cart"))


@bp.route("/cart/remove/<int:pid>", methods=["POST"])
def cart_remove(pid):
    cart = _get_cart()
    cart.pop(str(pid), None)
    _save_cart(cart)
    flash("已移除", "ok")
    return redirect(url_for("shop.cart"))


# ---------- 结算下单（生成核销码，待店员收款） ----------
@bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    user = g.user
    lines, total = _cart_lines(_get_cart(), user)
    if not lines:
        flash("购物车是空的", "warn")
        return redirect(url_for("shop.products"))

    if request.method == "POST":
        note = request.form.get("note", "").strip()
        code = gen_pickup_code()
        db = get_db()
        cur = db.execute(
            "INSERT INTO orders (user_id, type, total, status, pickup_code, note, created_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (user["id"], "goods", total, "pending", code, note, now_str()),
        )
        order_id = cur.lastrowid
        for ln in lines:
            p = ln["product"]
            db.execute(
                "INSERT INTO order_items (order_id, product_id, name_snapshot, price_snapshot, qty)"
                " VALUES (?,?,?,?,?)",
                (order_id, p["id"], p["name"], ln["unit"], ln["qty"]),
            )
        db.commit()
        _save_cart({})  # 清空购物车
        flash("下单成功！请到店出示核销码付款。", "ok")
        return redirect(url_for("shop.order_detail", oid=order_id))

    return render_template("checkout.html", lines=lines, total=total)


# ---------- 我的订单 ----------
@bp.route("/orders")
@login_required
def orders():
    rows = query(
        "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (g.user["id"],))
    return render_template("orders.html", orders=rows)


@bp.route("/order/<int:oid>")
@login_required
def order_detail(oid):
    o = query("SELECT * FROM orders WHERE id=? AND user_id=?",
              (oid, g.user["id"]), one=True)
    if o is None:
        flash("订单不存在", "error")
        return redirect(url_for("shop.orders"))
    items = query("SELECT * FROM order_items WHERE order_id=?", (oid,))
    plan = None
    if o["type"] == "vip" and o["plan_id"]:
        plan = query("SELECT * FROM vip_plans WHERE id=?", (o["plan_id"],), one=True)
    return render_template("order_detail.html", o=o, items=items, plan=plan)


@bp.route("/order/<int:oid>/cancel", methods=["POST"])
@login_required
def order_cancel(oid):
    o = query("SELECT * FROM orders WHERE id=? AND user_id=?",
              (oid, g.user["id"]), one=True)
    if o and o["status"] == "pending":
        execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
        flash("订单已取消", "ok")
    else:
        flash("该订单无法取消", "warn")
    return redirect(url_for("shop.order_detail", oid=oid))


# ---------- VIP 会员 ----------
@bp.route("/vip")
def vip():
    plans = query("SELECT * FROM vip_plans WHERE is_active=1 ORDER BY duration_days")
    return render_template("vip.html", plans=plans,
                           vip_active=is_vip_active(g.get("user")))


@bp.route("/vip/buy/<int:plan_id>", methods=["POST"])
@login_required
def vip_buy(plan_id):
    plan = query("SELECT * FROM vip_plans WHERE id=? AND is_active=1",
                 (plan_id,), one=True)
    if plan is None:
        flash("套餐不存在", "error")
        return redirect(url_for("shop.vip"))
    code = gen_pickup_code()
    order_id = execute(
        "INSERT INTO orders (user_id, type, total, status, pickup_code, plan_id, note, created_at)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (g.user["id"], "vip", plan["price"], "pending", code, plan_id,
         f"开通{plan['name']}", now_str()),
    )
    flash("会员订单已生成，请到店付款后由店员开通。", "ok")
    return redirect(url_for("shop.order_detail", oid=order_id))


# ---------- 个人中心 ----------
@bp.route("/me")
@login_required
def me():
    user = g.user
    order_count = query(
        "SELECT COUNT(*) c FROM orders WHERE user_id=? AND status='paid'",
        (user["id"],), one=True)["c"]
    vip_records = query(
        "SELECT vr.*, vp.name plan_name FROM vip_records vr"
        " LEFT JOIN vip_plans vp ON vp.id=vr.plan_id"
        " WHERE vr.user_id=? ORDER BY vr.id DESC", (user["id"],))
    return render_template("me.html", user=user, order_count=order_count,
                           vip_active=is_vip_active(user), vip_records=vip_records)
