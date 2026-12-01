#!/bin/bash

# Deploy AI Business Consultant

echo "Deploying AI Business Consultant..."

# Create directories
mkdir -p /home/ubuntu/BusinessAgent/consultant
mkdir -p /home/ubuntu/BusinessAgent/consultant/frontend

# Install additional dependencies
cd /home/ubuntu/BusinessAgent/backend
source venv/bin/activate
pip install websockets

# Set up Nginx for frontend
sudo tee /etc/nginx/sites-available/consultant << 'EOF'
server {
    listen 80;
    server_name _;

    # Frontend
    location / {
        root /home/ubuntu/BusinessAgent/consultant/frontend;
        index index.html;
        try_files $uri $uri/ /index.html;
    }

    # Backend API
    location /api {
        proxy_pass http://localhost:8002;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }

    # WebSocket
    location /ws {
        proxy_pass http://localhost:8002;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
EOF

# Enable site
sudo ln -sf /etc/nginx/sites-available/consultant /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx

# Create systemd service for backend
sudo tee /etc/systemd/system/consultant-backend.service << 'EOF'
[Unit]
Description=AI Business Consultant Backend
After=network.target postgresql.service

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/BusinessAgent/backend
Environment="PATH=/home/ubuntu/BusinessAgent/backend/venv/bin"
Environment="DATABASE_URL=postgresql://business_user:business_pass_2024@localhost/business_agent"
ExecStart=/home/ubuntu/BusinessAgent/backend/venv/bin/python3 /home/ubuntu/BusinessAgent/consultant/consultant_backend.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd and start service
sudo systemctl daemon-reload
sudo systemctl enable consultant-backend
sudo systemctl start consultant-backend

echo "Deployment complete!"
echo "Frontend: http://35.200.246.214"
echo "Backend API: http://35.200.246.214:8002"
echo "Check status: sudo systemctl status consultant-backend"
