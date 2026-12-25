FROM python:3.11-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-client \
        openssh-client \
        ca-certificates \
        tzdata \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system hotspotforge \
    && useradd --system \
        --gid hotspotforge \
        --create-home \
        hotspotforge

WORKDIR /opt/hotspotforge

USER hotspotforge

ENTRYPOINT ["python3"]
