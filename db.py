"""SQLite 数据访问助手。

设计原则：保持极简，原型够用。
- 每个请求一个连接，存在 flask.g 上，请求结束自动关闭。
- 返回 sqlite3.Row，可像字典一样按列名取值。
"""
import os
import sqlite3
from datetime import datetime

import click
from flask import current_app, g

# 数据库文件与 schema 都放在本文件同目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "iceshop.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def now_str():
    """当前时间字符串 'YYYY-MM-DD HH:MM:SS'。"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str():
    return datetime.now().strftime("%Y-%m-%d")


def get_db():
    """取当前请求的数据库连接（不存在则新建）。"""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---- 便捷查询封装 ----

def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    """执行写操作，返回 lastrowid，调用方负责 commit（或用 commit=True）。"""
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    last = cur.lastrowid
    cur.close()
    return last


def init_db():
    """按 schema.sql 建表（IF NOT EXISTS，重复执行安全）。"""
    db = get_db()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        db.executescript(f.read())
    db.commit()


def init_app(app):
    """注册到 Flask：请求结束关连接 + 命令行 `flask init-db` / `flask seed-db`。"""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_db_command)


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("已初始化数据库表结构。")


@click.command("seed-db")
def seed_db_command():
    from seed import seed_all
    init_db()
    seed_all()
    click.echo("已灌入示例数据（管理员 / VIP套餐 / 示例商品）。")
