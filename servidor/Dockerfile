FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# app.py entra na tarefa do servidor; chaves e segredos nunca entram na imagem.
CMD ["sleep", "infinity"]
