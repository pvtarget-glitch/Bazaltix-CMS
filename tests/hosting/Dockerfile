ARG PHP_IMAGE
FROM ${PHP_IMAGE}
ARG SERVER
ENV HOSTING_SERVER=${SERVER}
RUN set -eux; \
    apt-get update; \
    extra=""; if [ "$SERVER" = nginx ]; then extra=nginx; fi; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        cron msmtp libgd-dev libzip-dev $extra; \
    docker-php-ext-configure gd --with-jpeg --with-webp --with-freetype; \
    docker-php-ext-install -j2 gd zip; \
    rm -rf /var/lib/apt/lists/*; \
    cp "$PHP_INI_DIR/php.ini-production" "$PHP_INI_DIR/php.ini"; \
    printf '%s\n' 'memory_limit=128M' 'upload_max_filesize=64M' 'post_max_size=70M' \
        'sendmail_path="/usr/bin/msmtp --host=mailpit --port=1025 --tls=off --auth=off --from=notices@example.test -t"' \
        > "$PHP_INI_DIR/conf.d/zz-hosting.ini"; \
    printf '%s\n' 'MAILTO=""' '* * * * * www-data cd /var/www/bazaltix-cms && /usr/local/bin/php tools/send-notifications.php >> /tmp/notify.log 2>&1' > /etc/cron.d/bazaltix; \
    chmod 0644 /etc/cron.d/bazaltix
WORKDIR /var/www/bazaltix-cms
COPY site/ ./
COPY start.sh /usr/local/bin/start-hosting
RUN chmod -R a+rX . && chown -R www-data:www-data storage public/uploads && chmod 700 storage
CMD ["sh", "/usr/local/bin/start-hosting"]
