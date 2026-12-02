FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Só código-fonte e testes entram na imagem; chaves, certificados e segredos nunca (ver .dockerignore).
COPY *.py ./
COPY tests ./tests
CMD ["sleep", "infinity"]
