ARG REGISTRY=docker.io
FROM ${REGISTRY}/library/composer:2 AS composer
FROM ${REGISTRY}/library/php:8.5-apache AS base
RUN apt-get update && apt-get install -y --no-install-recommends libpng-dev libjpeg62-turbo-dev libfreetype6-dev libzip-dev libicu-dev ca-certificates \
 && docker-php-ext-configure gd --with-freetype --with-jpeg \
 && docker-php-ext-install -j1 mysqli pdo_mysql gd zip intl bcmath \
 && a2enmod rewrite headers && rm -rf /var/lib/apt/lists/* \
 && php -r 'exit(version_compare(PHP_VERSION,"8.5.12","<")?1:0);'
FROM base AS build
COPY --from=composer /usr/bin/composer /usr/local/bin/composer
RUN apt-get update && apt-get install -y --no-install-recommends git python3 unzip
COPY UPSTREAM /tmp/ref
COPY runtime /build
RUN chown root:root . && git init -q . && git fetch --depth 1 https://github.com/mahdiMGF2/mirzabot.git "$(cat /tmp/ref)" \
 && git checkout -q --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = "$(cat /tmp/ref)" \
 && rm -rf .git .github install install.sh && python3 /build/prepare.py . \
 && COMPOSER_ALLOW_SUPERUSER=1 composer install --no-dev --no-interaction --no-plugins --no-scripts --prefer-dist --optimize-autoloader \
 && composer check-platform-reqs --no-dev && php -l /build/control.php
FROM base
COPY --from=build /var/www/html/ /var/www/html/
COPY runtime/control.php /opt/control.php
COPY runtime/php.ini /usr/local/etc/php/conf.d/zz-mirza.ini
COPY runtime/apache.conf /etc/apache2/conf-enabled/zz-mirza.conf
RUN mkdir -p storage/cache && chown -R www-data:www-data storage && apache2ctl -t
