# Ubuntu 24.04 生产部署

本部署仅用 HTTP/IP，登录凭证不受 TLS 加密保护；备案与证书就绪后启用 HTTPS。公网只开放 80，SSH 22 应限制来源；不要开放 8000/3306。后端单 worker 同时承载定时任务，禁止横向复制后台服务。

## 1. 安装 Docker 和准备持久化目录

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2 git openssl
sudo systemctl enable --now docker
sudo docker pull mysql:8.0
sudo mkdir -p /data/video-rating/mysql
MYSQL_UID=$(sudo docker run --rm --entrypoint id mysql:8.0 -u mysql)
MYSQL_GID=$(sudo docker run --rm --entrypoint id mysql:8.0 -g mysql)
sudo chown "$MYSQL_UID:$MYSQL_GID" /data/video-rating/mysql
sudo chmod 750 /data/video-rating/mysql
```

不要假定 mysql UID 为 999 或 1000，以实际镜像查询结果为准。以下 docker 命令若当前用户没有权限，请加 sudo。

内存仅 3.6GB，建议准备 2GB swap 应对镜像构建峰值（先检查 `swapon --show`；已有 swap 时无需重复创建）：

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 2. 拉取项目并配置

```bash
git clone git@github.com:xysan/video_rating.git
cd video_rating
cp .env.example .env
chmod 600 .env
openssl rand -hex 32
nano .env
```

分别生成数据库密码、root 密码、JWT_SECRET 和管理员密码。DB_USER/DB_PASSWORD/DB_NAME 必须与 DATABASE_URL 中对应部分一致；DATABASE_URL 主机必须为 mysql，不能为 localhost。DB_HOST 用于标明部署主机，应用实际读取 DATABASE_URL。密码含特殊字符时仅连接串内需要 URL 编码。保持 VITE_API_BASE_URL=/，前端通过 Nginx 同源请求 /api。飞书真实凭证完整后设置 FEISHU_SYNC_ENABLED=true。不要提交 .env，不要公开 `docker compose config` 的完整输出。

## 3. 启动与初始化

```bash
docker compose --env-file .env config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 backend
docker compose exec backend python -m app.seed
curl -f http://127.0.0.1/api/health
```

浏览器访问 `http://服务器IP`。启动顺序为 MySQL 健康后启动后端，后端先迁移成功再启动单 worker Uvicorn，最后启动 Nginx。迁移失败不会继续启动应用。空数据库只生成管理员，不生成视频或算法假数据；真实基线和算法配置须按项目既有流程导入。已有真实数据库请先备份并还原到容器，不要直接搬运不同 MySQL 版本的数据目录。

MySQL 初始化环境变量只对空数据目录生效。已有数据修改 .env 不会自动更改数据库用户密码。数据位于 /data/video-rating/mysql，禁止删除该目录。

## 4. 日志、排错与资源

```bash
docker compose logs -f backend
docker compose logs --tail=100 mysql frontend
docker compose exec backend alembic current
docker stats --no-stream
docker compose restart backend
```

502 检查 backend 健康和迁移日志；数据库连接失败检查连接串及密码；OOM 检查 `sudo journalctl -k | grep -i oom`。服务设置内存上限和日志轮转，但构建不受运行内存上限保护，可用 `COMPOSE_PARALLEL_LIMIT=1 docker compose build` 串行构建。数据库限 50 连接、256MB buffer pool，性能监控关闭。

## 5. 更新与回滚

更新前记录版本并备份数据库：

```bash
git rev-parse HEAD
mkdir -p backups
chmod 700 backups
docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot --single-transaction --no-tablespaces "$MYSQL_DATABASE"' > "backups/appdb-$(date +%Y%m%d-%H%M%S).sql"
git pull --ff-only
docker compose up -d --build
docker compose ps
curl -f http://127.0.0.1/api/health
```

备份移到安全存储，不要提交 Git。回滚代码可 `git checkout <更新前提交号>` 后重新 build/up；数据库迁移可能不兼容旧代码，先停 backend/frontend 并按对应迁移说明回滚，或恢复备份，禁止盲目 downgrade。`docker compose down` 不删除宿主机数据，但不要手动清空 /data/video-rating/mysql。

## 6. HTTPS 与配置选择

当前不用域名或 HTTPS，Compose 预留 443 注释，但只取消注释并不会获得 TLS；需同时配置证书和 Nginx SSL server。生产仅使用根目录 docker-compose.yml，不叠加旧 docker-compose.prod.yml。

## 本地验证范围

配置需在具有 Docker 的 Ubuntu 服务器执行上述健康检查；未在服务器运行前，不视为生产验收通过。
