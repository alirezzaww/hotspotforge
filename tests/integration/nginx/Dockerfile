FROM hotspotforge-freeradius:test AS certificates

FROM ubuntu:22.04

COPY --from=certificates /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt

ENV DEBIAN_FRONTEND=noninteractive

RUN sed -i 's|http:|https:|g' /etc/apt/sources.list

RUN apt-get -o Acquire::Retries=5 -o Acquire::https::Timeout=60 update && apt-get -o Acquire::Retries=5 -o Acquire::https::Timeout=60 install -y --no-install-recommends \
    nginx \
    php8.1-fpm \
    php8.1-pgsql \
    php8.1-sqlite3 \
    php8.1-mbstring \
    php8.1-xml \
    php8.1-curl \
    postgresql-client \
    openssl \
    ca-certificates \
    curl \
    python3 \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system hotspotforge-panel \
    && useradd --system \
       --gid hotspotforge-panel \
       --no-create-home \
       --shell /usr/sbin/nologin \
       hotspotforge-panel

RUN install -d -m 755 /run/php \
    && install -d -m 755 /opt/hotspotforge/panel \
    && install -d -m 750 \
       -o root -g hotspotforge-panel \
       /etc/hotspotforge/secrets \
    && install -d -m 700 \
       -o hotspotforge-panel -g hotspotforge-panel \
       /var/lib/hotspotforge \
       /var/lib/hotspotforge/sessions

RUN rm -f /etc/nginx/sites-enabled/default \
    && rm -f /etc/php/8.1/fpm/pool.d/www.conf

CMD ["nginx", "-g", "daemon off;"]
