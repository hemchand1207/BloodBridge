#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
domain=${1:?domain}
table=${2:?DynamoDB table}
region=${3:?AWS region}
email=${4:?certificate contact email}
[[ $domain =~ ^[a-z0-9.-]+$ && $table =~ ^[A-Za-z0-9_.-]+$ && $region =~ ^[a-z0-9-]+$ ]]
if [[ -e /etc/bloodbridge.env ]]; then echo "Already configured. See README for updates."; exit 1; fi
apt-get update
apt-get install -y python3-venv nginx certbot curl
systemctl stop nginx
certbot certonly --standalone --non-interactive --agree-tos -m "$email" -d "$domain"
id bloodbridge >/dev/null 2>&1 || useradd -r -s /usr/sbin/nologin bloodbridge
mkdir -p /opt/bloodbridge
cp -r app.py storage.py requirements.txt templates static /opt/bloodbridge/
python3 -m venv /opt/bloodbridge/venv
/opt/bloodbridge/venv/bin/pip install -r requirements.txt
install -m 600 /dev/null /etc/bloodbridge.env
printf 'BB_TABLE=%s\nAWS_DEFAULT_REGION=%s\nBB_SECRET=%s\n' "$table" "$region" "$(openssl rand -hex 32)" > /etc/bloodbridge.env
install -m 644 deploy/bloodbridge.service /etc/systemd/system/
sed "s/DOMAIN/$domain/g" deploy/nginx.conf >/etc/nginx/sites-available/bloodbridge
ln -sf /etc/nginx/sites-available/bloodbridge /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl daemon-reload
systemctl enable --now bloodbridge nginx
mkdir -p /etc/letsencrypt/renewal-hooks/{pre,post}
for phase in pre post; do
  action=stop
  if [[ $phase == post ]]; then action=start; fi
  hook=/etc/letsencrypt/renewal-hooks/$phase/bloodbridge
  printf '#!/bin/sh\nsystemctl %s nginx\n' "$action" > "$hook"
  chmod 755 "$hook"
done
curl --retry 8 --retry-connrefused --retry-delay 2 -fsS "https://$domain/health"
