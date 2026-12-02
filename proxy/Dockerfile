FROM nginx:1.29-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl bash \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /proxy
# Só o modelo de configuração e o entrypoint entram na imagem. Chave, senha e token ficam fora: a chave
# no volume proxy_dados (cifrada), a senha e o token só na tmpfs (/dev/shm) em tempo de execução.
COPY nginx.conf.modelo /proxy/nginx.conf.modelo
COPY entrypoint.sh /proxy/entrypoint.sh
RUN chmod +x /proxy/entrypoint.sh
ENTRYPOINT ["/proxy/entrypoint.sh"]
