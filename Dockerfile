
# catamount —— 多阶段构建：builder 只用来预编译字节码，runtime 精简
FROM python:3.13-slim AS builder

WORKDIR /src
COPY catamount/ ./catamount/
COPY config.yaml ./
# 预编译：让容器启动时不花时间在 import 上；顺手当作语法检查
RUN python -m compileall -q catamount

FROM python:3.13-slim AS runtime

LABEL org.opencontainers.image.title="catamount" \
      org.opencontainers.image.description="Mount any MCP server as a read-only filesystem" \
      org.opencontainers.image.source="https://github.com/huzjie/catamount" \
      org.opencontainers.image.licenses="MIT"

# 非 root 运行。挂载点是只读的，但 runtime 仍需要 /tmp 写临时文件。
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin catamount

WORKDIR /app
COPY --from=builder /src/catamount ./catamount
COPY --from=builder /src/config.yaml ./
COPY configs/ ./configs/
COPY --chown=catamount:catamount --from=builder /src/catamount/__pycache__ ./catamount/__pycache__ || true

RUN mkdir -p /app/mnt /app/data/replay && chown -R catamount:catamount /app

USER catamount
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

EXPOSE 8765

# /health 是 obs/http.py 里真实存在的端点，不是占位
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; \
sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8765/health',timeout=3).status==200 else 1)"

ENTRYPOINT ["python", "-m", "catamount"]
CMD ["serve", "--config", "configs/http-gateway.yaml"]
