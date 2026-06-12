-- 冰纷溜冰场 — 数据库结构 (SQLite)
-- 所有金额单位：元（REAL）。时间统一存字符串 'YYYY-MM-DD HH:MM:SS'。

PRAGMA foreign_keys = ON;

-- 用户（顾客 + 管理员，用 is_admin 区分）
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    phone         TEXT    NOT NULL UNIQUE,          -- 手机号，当登录账号
    password_hash TEXT    NOT NULL,
    name          TEXT    NOT NULL DEFAULT '',
    is_admin      INTEGER NOT NULL DEFAULT 0,
    is_vip        INTEGER NOT NULL DEFAULT 0,
    vip_expire    TEXT,                             -- VIP 到期日 'YYYY-MM-DD'，NULL=非会员
    balance       REAL    NOT NULL DEFAULT 0,       -- 预留：储值余额（原型暂不用）
    created_at    TEXT    NOT NULL
);

-- 商品（门票/租赁/零食饮料等都当商品）
CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    category    TEXT    NOT NULL DEFAULT '其他',     -- 门票 / 租赁 / 零食饮料 / 其他
    price       REAL    NOT NULL,                    -- 普通价
    vip_price   REAL    NOT NULL,                    -- 会员价（>= 0，可等于 price）
    stock       INTEGER NOT NULL DEFAULT 0,          -- 库存；-1 表示不限量
    emoji       TEXT    NOT NULL DEFAULT '🛒',        -- 占位图标
    description TEXT    NOT NULL DEFAULT '',
    is_active   INTEGER NOT NULL DEFAULT 1,          -- 0=下架
    created_at  TEXT    NOT NULL
);

-- VIP 套餐
CREATE TABLE IF NOT EXISTS vip_plans (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,                  -- 如 “月卡”
    price         REAL    NOT NULL,
    duration_days INTEGER NOT NULL,                  -- 有效天数
    description   TEXT    NOT NULL DEFAULT '',
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL
);

-- 订单（商品单 type='goods'；会员单 type='vip'）
CREATE TABLE IF NOT EXISTS orders (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id),
    type         TEXT    NOT NULL DEFAULT 'goods',   -- goods / vip
    total        REAL    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'pending', -- pending（待付款）/ paid（已收款完成）/ cancelled
    pickup_code  TEXT    NOT NULL,                    -- 6位核销码
    plan_id      INTEGER REFERENCES vip_plans(id),    -- 仅会员单使用
    note         TEXT    NOT NULL DEFAULT '',
    created_at   TEXT    NOT NULL,
    paid_at      TEXT                                 -- 确认收款时间
);

-- 订单明细（仅商品单）
CREATE TABLE IF NOT EXISTS order_items (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id       INTEGER NOT NULL REFERENCES orders(id),
    product_id     INTEGER REFERENCES products(id),
    name_snapshot  TEXT    NOT NULL,                 -- 下单时的名称/单价快照（商品改名也不影响历史单）
    price_snapshot REAL    NOT NULL,
    qty            INTEGER NOT NULL
);

-- 会员开通/续费流水
CREATE TABLE IF NOT EXISTS vip_records (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    plan_id    INTEGER REFERENCES vip_plans(id),
    amount     REAL    NOT NULL,
    start_date TEXT    NOT NULL,                     -- 'YYYY-MM-DD'
    end_date   TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_user   ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_items_order   ON order_items(order_id);
