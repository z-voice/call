ARG BUILD_FROM=ghcr.io/home-assistant/amd64-base:3.21
FROM ${BUILD_FROM}

# Asterisk 20 with SRTP, and Python with Pydantic for the settings (Alpine 3.21: pydantic 2.9)
RUN apk add --no-cache asterisk asterisk-srtp python3 py3-pydantic openssl ca-certificates \
 && rm -rf /etc/asterisk/*

COPY src/zvoice_call /opt/zvoice/zvoice_call
WORKDIR /opt/zvoice

# The launcher checks the settings, writes Asterisk's configuration, then becomes Asterisk.
ENTRYPOINT []
CMD ["python3", "-m", "zvoice_call"]
