# 冰纷溜冰场 · 网页店铺（原型）

一个跑在网页上、手机浏览器可用的溜冰场店铺，支持**会员（VIP）**与**商品购买**。
支付采用**线下付款 + 线上记账**：顾客下单生成核销码，到店付现/扫码，店员在后台“确认收款”完成。

技术栈：Python + Flask + SQLite + 服务端渲染网页（无需 Node/打包）。

---

## 一、启动

```bash
bash /data/iceshop/run.sh
```

然后浏览器打开：

- 本机：`http://localhost:5000`
- 手机 / 局域网：`http://<服务器IP>:5000`（启动时会打印 IP）

首次启动会自动建库并灌入示例数据（商品、3 档会员套餐、管理员账号）。

**默认管理员**：账号 `admin` ，密码 `admin123`（请尽快在……见下「修改密码」）。

停止：在运行的终端按 `Ctrl+C`。

---

## 二、怎么用（核心流程）

### 顾客端
1. 注册 / 登录（手机号当账号）
2. 浏览「商品」→ 加入购物车 → 结算下单
3. 拿到 **6 位核销码**，到店出示、付款
4. 「我的 → 我的订单」可查看状态
5. 「会员」页选套餐开通，同样到店付款后由店员确认开通

### 后台端（管理员登录后右上角「后台」进入）
- **概览**：今日营收、待收款订单、有效会员数
- **订单**：可按核销码查找；点「确认收款」即完成记账（商品单扣库存；会员单自动开通/续费 VIP）
- **商品**：增删改、改价、改库存、上下架
- **会员**：查看顾客、手动延长/缩短会员天数
- **套餐**：管理 VIP 套餐

> 线下付款的「记账」就是后台点「确认收款」这一步。

---

## 三、常见修改

| 想改什么 | 改哪里 |
|---------|--------|
| 店名 / 营业时间 / 地址 / 电话 | `app.py` 顶部 `SHOP = {...}` |
| 商品分类 | `app.py` 顶部 `CATEGORIES = [...]` |
| 初始示例商品 / 套餐 | `seed.py`（仅对**全新数据库**生效） |
| 改管理员密码 | 见下 |
| 会话密钥（正式使用务必改） | `run.sh` 里的 `ICESHOP_SECRET` |

### 修改管理员密码 / 重置数据
```bash
cd /data/iceshop
export PYTHONPATH="$(pwd)/.libs"
# 改密码：
/home/zm/anaconda3/bin/python -c "
from app import app; from db import get_db
from werkzeug.security import generate_password_hash
with app.app_context():
    db=get_db(); db.execute('UPDATE users SET password_hash=? WHERE phone=?',
        (generate_password_hash('你的新密码'),'admin')); db.commit(); print('已修改')
"

# 彻底重置（清空所有数据，重新灌示例数据）：
rm -f iceshop.db && bash run.sh   # 重新启动即自动重建
```

---

## 四、项目结构

```
/data/iceshop/
├── run.sh              # 启动脚本
├── app.py              # 应用入口、店铺信息、注册路由
├── db.py               # SQLite 连接/查询助手、建表
├── schema.sql          # 数据表结构
├── seed.py             # 示例数据
├── helpers.py          # 登录态、权限、会员价、核销码
├── routes_auth.py      # 注册/登录/退出
├── routes_shop.py      # 顾客端
├── routes_admin.py     # 后台
├── templates/          # 页面（admin/ 为后台）
├── static/style.css    # 样式（移动优先）
├── .libs/              # Flask 等依赖（装在本地，不占 /home）
└── iceshop.db          # 数据库（首次启动自动生成）
```

---

## 五、注意事项（原型 → 上线）

当前是**原型**，可演示完整流程。若要真实运营，后续需要：

1. **真实支付**：接入微信支付/支付宝（需企业资质和商户号），替换「确认收款」环节。
2. **正式部署**：用 gunicorn + nginx 替代内置开发服务器；配置域名、HTTPS、备案。
3. **数据安全**：定期备份 `iceshop.db`；更换 `ICESHOP_SECRET`。
4. **并发**：SQLite 适合小店；流量大可换 PostgreSQL。

现阶段不需要这些，能跑通流程即可。
