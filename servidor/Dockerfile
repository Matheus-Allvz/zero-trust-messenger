FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Só o código entra na imagem; chaves e segredos nunca (o token vem do ambiente).
COPY app.py .
EXPOSE 8000
# 1 processo com várias threads: a trava do app.py protege a gravação (ADR-002).
CMD ["gunicorn", "--workers", "1", "--threads", "8", "--bind", "0.0.0.0:8000", "--access-logfile", "-", "app:app"]
