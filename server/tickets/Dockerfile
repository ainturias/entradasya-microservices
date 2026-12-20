# Imagen base
FROM python:3.14-slim-bookworm

# Preparar la aplicación
WORKDIR /app
# tzdata cambia con cada actualización de Debian; fijar su versión rompería el build
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o 10001 -g 10001 /data/tickets
COPY requirements.txt ./
# pip y setuptools solo sirven para instalar; se quitan de la imagen final
# (trivy: CVE-2025-47273 en el setuptools que declara pip)
RUN pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y setuptools pip
COPY app/ ./app/

# Configuración de ejecución
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TICKETS_DIR=/data/tickets
EXPOSE 8005
USER 10001:10001
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005"]
