FROM hotspotforge-freeradius:test AS certificates

FROM ubuntu:22.04

COPY --from=certificates /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt

ENV DEBIAN_FRONTEND=noninteractive

COPY installer/packages.txt /tmp/packages.txt

RUN printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d \
    && chmod 755 /usr/sbin/policy-rc.d

RUN sed -i 's|http:|https:|g' /etc/apt/sources.list \
    && apt-get -o Acquire::Retries=5 update \
    && xargs apt-get install -y --no-install-recommends \
        < /tmp/packages.txt \
    && apt-get install -y --no-install-recommends \
        curl \
        systemd \
        dbus \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/test

CMD ["/bin/bash"]
