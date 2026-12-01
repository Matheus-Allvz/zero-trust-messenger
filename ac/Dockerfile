FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl bash ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /ac
# Scripts e perfis da AC entram nas tarefas da Etapa 2; chaves e segredos nunca entram na imagem.
CMD ["sleep", "infinity"]
