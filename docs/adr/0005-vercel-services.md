# 0005. Front e API no mesmo domínio com Vercel Services

**Situação:** aceita

## Contexto
A demo precisava ser gratuita e ter o React e o Django no ar.

## Decisão
Um projeto só na Vercel com dois serviços: `/api`, `/admin` e `/static` vão para o Django (WSGI); o resto vai para o React. Banco PostgreSQL no Neon. Toda configuração vem de variáveis de ambiente (12-Factor).

## Consequências
- Mesmo domínio: sem CORS em produção.
- Preço: sem processo rodando o tempo todo, não há worker do Celery (ver 0003) e as migrations rodam por um workflow do GitHub Actions, não no deploy.
- Arquivos chamados `Dockerfile` na raiz ou em `frontend/` confundem a detecção da Vercel; por isso eles moram em `docker/`.
