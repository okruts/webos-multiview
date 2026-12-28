FROM python:3.14.9-alpine3.24
RUN apk add --no-cache openssh-client-default openssh-keygen tzdata \
 && pip install --no-cache-dir --root-user-action=ignore paho-mqtt==2.2.0
COPY service.py /app/service.py
ARG BUILD_VERSION BUILD_ARCH
LABEL io.hass.version="${BUILD_VERSION}" io.hass.type="app" io.hass.arch="${BUILD_ARCH}"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "/app/service.py"]
