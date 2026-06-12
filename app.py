"""冰纷溜冰场 — 网页店铺（原型）

技术栈：Flask + SQLite + Jinja2 服务端渲染。
支付模式：线下付款 + 线上记账（顾客下单生成核销码，店员后台确认收款）。

运行：见 run.sh / README.md
"""
import os

from flask import Flask, g, redirect, session, url_for

import db
from helpers import load_logged_in_user

# 店铺信息（改这里即可换店名/营业时间）
SHOP = {
    "name": "冰纷溜冰场",
    "slogan": "在城市中心，滑出快乐",
    "hours": "每日 10:00 - 22:00",
    "address": "示例市示例区冰雪路 1 号",
    "phone": "400-000-0000",
}

# 商品分类（用于筛选）
CATEGORIES = ["门票", "租赁", "零食饮料", "其他"]


def create_app():
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("ICESHOP_SECRET", "dev-secret-change-me"),
        SHOP=SHOP,
        CATEGORIES=CATEGORIES,
    )

    # 数据库：注册关闭钩子 + CLI 命令
    db.init_app(app)

    # 首次启动若无数据库则自动建表并灌示例数据
    with app.app_context():
        if not os.path.exists(db.DB_PATH):
            db.init_db()
            from seed import seed_all
            seed_all()
            app.logger.info("首次启动：已创建数据库并灌入示例数据。")

    # 每个请求前加载登录用户到 g.user
    @app.before_request
    def _load_user():
        load_logged_in_user()

    # 模板全局变量：店铺信息 + 当前用户 + 购物车数量
    @app.context_processor
    def inject_globals():
        cart = session.get("cart", {})
        cart_count = sum(cart.values()) if cart else 0
        return dict(shop=SHOP, current_user=g.get("user"), cart_count=cart_count,
                    categories=CATEGORIES)

    # 注册路由蓝图
    from routes_auth import bp as auth_bp
    from routes_shop import bp as shop_bp
    from routes_admin import bp as admin_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(shop_bp)
    app.register_blueprint(admin_bp)

    @app.route("/")
    def index():
        return redirect(url_for("shop.home"))

    return app


app = create_app()

if __name__ == "__main__":
    # 绑定 0.0.0.0 便于手机/局域网访问
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
