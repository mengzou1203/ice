"""灌入示例数据：默认管理员、VIP 套餐、示例商品。

可重复执行：已存在则跳过，不会重复插入。
"""
from werkzeug.security import generate_password_hash

from db import get_db, query, now_str

# 默认管理员账号（首次登录后请改密码）
ADMIN_PHONE = "admin"
ADMIN_PASSWORD = "admin123"

VIP_PLANS = [
    # (名称, 价格, 天数, 说明)
    ("月卡", 99.0, 30, "30天有效，全场商品享会员价"),
    ("季卡", 259.0, 90, "90天有效，更划算，全场会员价"),
    ("年卡", 899.0, 365, "365天有效，最超值，全场会员价"),
]

PRODUCTS = [
    # (名称, 分类, 普通价, 会员价, 库存, emoji, 说明)
    ("成人门票（2小时）", "门票", 50.0, 40.0, -1, "🎫", "含入场及基础滑行，限2小时"),
    ("儿童门票（2小时）", "门票", 35.0, 28.0, -1, "🎟️", "1.4米以下儿童，需家长陪同"),
    ("全天通票", "门票", 88.0, 70.0, -1, "🌟", "当日不限时入场"),
    ("租冰鞋", "租赁", 20.0, 15.0, 200, "⛸️", "各码数可选，归还退押金"),
    ("护具套装", "租赁", 15.0, 10.0, 100, "🛡️", "护膝护肘头盔，安全必备"),
    ("储物柜", "租赁", 10.0, 8.0, 50, "🔐", "贵重物品寄存，当日有效"),
    ("热可可", "零食饮料", 12.0, 10.0, 300, "☕", "冰场必备暖饮"),
    ("矿泉水", "零食饮料", 3.0, 3.0, 500, "💧", "550ml"),
    ("薯条", "零食饮料", 15.0, 13.0, 200, "🍟", "现炸大份"),
    ("能量棒", "零食饮料", 8.0, 7.0, 200, "🍫", "补充体力"),
]


def seed_all():
    db = get_db()
    ts = now_str()

    # 管理员
    if not query("SELECT 1 FROM users WHERE phone=?", (ADMIN_PHONE,), one=True):
        db.execute(
            "INSERT INTO users (phone, password_hash, name, is_admin, created_at) VALUES (?,?,?,1,?)",
            (ADMIN_PHONE, generate_password_hash(ADMIN_PASSWORD), "管理员", ts),
        )

    # VIP 套餐
    for name, price, days, desc in VIP_PLANS:
        if not query("SELECT 1 FROM vip_plans WHERE name=?", (name,), one=True):
            db.execute(
                "INSERT INTO vip_plans (name, price, duration_days, description, created_at) VALUES (?,?,?,?,?)",
                (name, price, days, desc, ts),
            )

    # 商品
    for name, cat, price, vip_price, stock, emoji, desc in PRODUCTS:
        if not query("SELECT 1 FROM products WHERE name=?", (name,), one=True):
            db.execute(
                "INSERT INTO products (name, category, price, vip_price, stock, emoji, description, created_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (name, cat, price, vip_price, stock, emoji, desc, ts),
            )

    db.commit()
