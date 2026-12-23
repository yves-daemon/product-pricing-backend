#!/bin/bash

set -e

echo "🔄 Restarting Gunicorn..."
sudo systemctl restart gunicorn

echo "🔄 Restarting Nginx..."
sudo systemctl restart nginx

echo "✅ Checking service status..."
sudo systemctl --no-pager status gunicorn nginx

echo "✅ All done."
