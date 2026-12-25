FROM php:8.2-cli-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpq-dev \
        postgresql-client \
        ca-certificates \
    && docker-php-ext-install -j2 pdo_pgsql \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

CMD ["php", "-S", "0.0.0.0:8080"]
