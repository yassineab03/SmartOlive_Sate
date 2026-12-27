FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

ENV CI=true PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /opt/olivesmart-ci
COPY requirements-linux-cpu.lock.txt ./
RUN pip install --no-cache-dir -r requirements-linux-cpu.lock.txt \
    && pip install --no-cache-dir pytest==9.0.2 httpx==0.28.1 pytest-cov==7.0.0 \
    && pip check \
    && useradd --uid 1000 --create-home ci
USER ci
WORKDIR /workspace
CMD ["python", "--version"]
