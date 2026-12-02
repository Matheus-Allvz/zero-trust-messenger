FROM nginx:1.29-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /proxy
# nginx.conf.modelo e entrypoint.sh entram nas tarefas da Etapa 3; chaves e segredos nunca entram na imagem.
ENTRYPOINT []
CMD ["sleep", "infinity"]
