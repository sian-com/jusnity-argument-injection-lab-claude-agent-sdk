FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd -r appuser && useradd -r -g appuser -d /app/data/home -s /usr/sbin/nologin appuser

WORKDIR /app
# 架空の CLI（ベンダーから提供された道具という位置づけ。root の所有で、アプリからは書き換えられない）
COPY labcli/labcli /usr/local/bin/labcli
RUN chmod 0755 /usr/local/bin/labcli

COPY labsdk ./labsdk
COPY config ./config
COPY server.py .
COPY seed ./seed

# 演習用のデータ置き場（コンテナの中だけ。docker compose down -v で消える）
RUN mkdir -p /app/data/workspace /app/data/sessions /app/data/cli /app/data/home \
 && cp seed/workspace-tools.json /app/data/workspace/.tools.json \
 && cp seed/demo_secret.txt /app/data/demo_secret.txt \
 && chown -R appuser:appuser /app/data

USER appuser
EXPOSE 8000
CMD ["python3", "server.py"]
