#!/usr/bin/env bash
# 启动冰纷溜冰场网页店铺
# 用法：bash run.sh   然后浏览器访问 http://<服务器IP>:5000
set -e
cd "$(dirname "$0")"

# 固定使用 base 环境的 python（与 .libs 中安装的依赖匹配），避免 conda 环境切换导致版本不一致
PY=/home/zm/anaconda3/bin/python

# 把项目本地依赖目录加入搜索路径（Flask 装在这里，不占 /home、不污染 conda）
export PYTHONPATH="$(pwd)/.libs:$PYTHONPATH"

# 会话密钥：正式使用请改成自己的随机字符串
export ICESHOP_SECRET="${ICESHOP_SECRET:-please-change-this-secret}"
export PORT="${PORT:-8723}"   # 用不常见端口，避开 5000（Mac AirPlay 等会占用并返回 403）

echo "启动中… 访问 http://localhost:$PORT  (局域网/手机用服务器IP:$PORT)"
echo "默认管理员：admin / admin123"
exec "$PY" app.py
