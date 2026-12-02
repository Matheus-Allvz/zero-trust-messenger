FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# O código do cliente entra nas tarefas das Etapas 4 a 7; chaves e segredos nunca entram na imagem.
CMD ["sleep", "infinity"]
