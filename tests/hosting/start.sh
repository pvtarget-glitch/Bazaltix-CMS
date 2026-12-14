#!/bin/sh
set -eu
cron
if [ "$HOSTING_SERVER" = apache ]; then
    a2enmod ssl rewrite headers
    a2dissite 000-default
    cat >/etc/apache2/sites-enabled/hosting.conf <<'APACHE'
<VirtualHost *:443>
    ServerName localhost
    SSLEngine on
    SSLCertificateFile /tmp/site.crt
    SSLCertificateKeyFile /tmp/site.key
    Include /var/www/bazaltix-cms/deploy/apache.conf.example
</VirtualHost>
APACHE
    exec apache2-foreground
fi

# Use the shipped virtual host with the official FPM image's TCP listener.
sed 's@unix:/run/php/php8.3-fpm.sock@127.0.0.1:9000@' deploy/nginx.conf.example > /etc/nginx/site.inc
rm -f /etc/nginx/sites-enabled/default
cat >/etc/nginx/conf.d/hosting.conf <<'NGINX'
server {
    listen 443 ssl;
    server_name localhost;
    ssl_certificate /tmp/site.crt;
    ssl_certificate_key /tmp/site.key;
    include /etc/nginx/site.inc;
}
NGINX
php-fpm -D
nginx -t
exec nginx -g 'daemon off;'
