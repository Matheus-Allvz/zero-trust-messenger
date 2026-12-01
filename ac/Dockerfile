FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl bash ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /ac
# Só perfis e scripts entram na imagem (TDD §4.2); chaves, senhas e matrícula vêm do volume e do ambiente.
COPY openssl /ac/openssl
COPY scripts /ac/scripts
RUN chmod +x /ac/scripts/*.sh
CMD ["sleep", "infinity"]
