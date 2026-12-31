# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS redis-source
RUN apt-get -o APT::Update::Error-Mode=any update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg

# Check the only primary fingerprint before trusting the downloaded file.
RUN set -eu; \
    curl -fsSL https://packages.redis.io/keys/deb -o /tmp/redis.asc; \
    gpg --batch --with-colons --show-keys /tmp/redis.asc > /tmp/key-info; \
    fingerprints="$(awk -F: '$1=="pub"{want=1; next} want && $1=="fpr"{print $10; want=0}' /tmp/key-info)"; \
    test "$fingerprints" = "7D18B3118601AE8E7164060C1DAFBC586C45B649"; \
    gpg --batch --dearmor -o /usr/share/keyrings/redis-archive-keyring.gpg /tmp/redis.asc; \
    chmod 0644 /usr/share/keyrings/redis-archive-keyring.gpg

RUN echo 'deb [signed-by=/usr/share/keyrings/redis-archive-keyring.gpg] https://packages.redis.io/deb bookworm main' \
    > /etc/apt/sources.list.d/redis.list

# Disposable negative control. The Debian archive key cannot sign for Redis.
FROM redis-source AS wrong-signer
RUN sed -i 's|/redis-archive-keyring.gpg|/debian-archive-keyring.gpg|' /etc/apt/sources.list.d/redis.list
RUN apt-get -o APT::Update::Error-Mode=any update

FROM redis-source AS redis-check
RUN apt-get -o APT::Update::Error-Mode=any update \
 && apt-cache madison redis-tools > /tmp/redis-versions \
 && grep -m1 -F 'packages.redis.io/deb' /tmp/redis-versions
