FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        freeradius \
        freeradius-postgresql \
        freeradius-utils \
        postgresql-client \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

CMD ["freeradius", "-f"]
