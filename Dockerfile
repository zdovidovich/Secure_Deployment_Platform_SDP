FROM python:3.13.18-alpine

WORKDIR /SDP

RUN apk update && apk upgrade
RUN apk add --no-cache ansible=14.0.0-r0 openssh-client=10.3_p1-r2 curl
RUN rm -rf /var/lib/apk /etc/apk/cache

# Непривилегированный пользователь для запуска приложения
RUN addgroup -S sdp && adduser -S sdp -G sdp

# Директория для аудит-логов деплоев (пробрасывается как volume в docker-compose)
RUN mkdir -p /var/log/sdp/deployments && chown -R sdp:sdp /var/log/sdp


COPY ./app/requirements.txt /SDP/app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip==26.0.1 && \
    pip install --no-cache-dir -r /SDP/app/requirements.txt
        
RUN ansible-galaxy collection install --no-cache community.docker

ARG TRIVY_VERSION=0.76.2
ARG HADOLINT_VERSION=2.15.1

RUN set -eux; \
    TRIVY_SHA256="bc0fc726e017b8927a62b2d3531d7a84ee01769daf5c99ed866dced54089fdbf"; \
    wget -q "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz" -O /tmp/trivy.tar.gz; \
    echo "${TRIVY_SHA256}  /tmp/trivy.tar.gz" | sha256sum -c -; \
    tar -xzf /tmp/trivy.tar.gz -C /tmp && \
    mv /tmp/trivy /usr/local/bin/trivy && \
    chmod +x /usr/local/bin/trivy && \
    rm /tmp/trivy.tar.gz && \
    trivy image --download-db-only

RUN set -eux; \
    HADOLINT_SHA256="c7187db94eeeeca956519a6af171adc31453941a1e777961f6e680f697c8c507"; \
    wget -q "https://github.com/hadolint/hadolint/releases/download/v${HADOLINT_VERSION}/hadolint-linux-x86_64" -O /tmp/hadolint; \
    echo "${HADOLINT_SHA256}  /tmp/hadolint" | sha256sum -c -; \
    mv /tmp/hadolint /usr/local/bin/hadolint && \
    chmod +x /usr/local/bin/hadolint

COPY --chown=sdp:sdp . /SDP/

# Делаем директории записываемыми для sdp пользователя (inventory для Ansible, логи)
RUN chown -R sdp:sdp /SDP/ansible/inventory /SDP/app

EXPOSE 8080

# Запуск через production WSGI-сервер Gunicorn от имени sdp пользователя.
# --timeout 120: SSE-поток /deployments/<id>/events живёт дольше дефолтных 30с,
# при дефолте sync-воркер убивался по WORKER TIMEOUT прямо во время деплоя
# (приложение дополнительно ограничивает длительность потока SDP_SSE_STREAM_TIMEOUT).
USER sdp
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "--graceful-timeout", "30", "--keep-alive", "5", "--chdir", "/SDP/app", "app:app"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1
