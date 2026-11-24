#!/bin/bash
set -euxo pipefail

export DEBIAN_FRONTEND=noninteractive

apt-get update -y
apt-get install -y \
  python3 python3-venv python3-pip \
  git curl unzip nginx \
  libgl1 libglib2.0-0

# Install AWS CLI v2 if not present
if ! command -v aws >/dev/null 2>&1; then
  curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o /tmp/awscliv2.zip
  unzip -q /tmp/awscliv2.zip -d /tmp
  /tmp/aws/install
  rm -rf /tmp/aws /tmp/awscliv2.zip
fi

# Install Node.js 20 LTS (for optional frontend builds on EC2)
if ! command -v node >/dev/null 2>&1; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y nodejs
fi

# Create 4 GB swap file as safety buffer for PyTorch model loading on 8 GB RAM
if [ ! -f /swapfile ]; then
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# Prepare repo directory
APP_DIR="/home/ubuntu/PaperGuard"
if [ ! -d "$APP_DIR/.git" ]; then
  sudo -u ubuntu git clone --branch "${git_branch}" "${git_repo_url}" "$APP_DIR" || mkdir -p "$APP_DIR"
  chown -R ubuntu:ubuntu "$APP_DIR"
fi

# Configure Nginx reverse proxy (port 80 -> FastAPI 127.0.0.1:8000)
cat > /etc/nginx/sites-available/paperguard <<'NGINX'
server {
    listen 80 default_server;
    server_name _;

    client_max_body_size 150M;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_connect_timeout 60s;
        proxy_send_timeout 300s;
    }
}
NGINX

rm -f /etc/nginx/sites-enabled/default
ln -sf /etc/nginx/sites-available/paperguard /etc/nginx/sites-enabled/paperguard
nginx -t && systemctl enable --now nginx

# Configure systemd service for PaperGuard backend
cat > /etc/systemd/system/paperguard.service <<SERVICE
[Unit]
Description=PaperGuard FastAPI Backend
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/PaperGuard
Environment="PATH=/home/ubuntu/PaperGuard/.venv/bin:/usr/local/bin:/usr/bin:/bin"
Environment="PAPERG_S3_MODELS_BUCKET=${models_bucket}"
ExecStart=/home/ubuntu/PaperGuard/.venv/bin/python platform/backend/run.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICE

# Allow ubuntu user to restart paperguard without password (for GitHub Actions)
echo "ubuntu ALL=(ALL) NOPASSWD: /bin/systemctl restart paperguard, /bin/systemctl status paperguard" > /etc/sudoers.d/paperguard
chmod 440 /etc/sudoers.d/paperguard

systemctl daemon-reload
systemctl enable paperguard

echo "PaperGuard EC2 bootstrap complete." > /home/ubuntu/bootstrap_done.txt
chown ubuntu:ubuntu /home/ubuntu/bootstrap_done.txt
