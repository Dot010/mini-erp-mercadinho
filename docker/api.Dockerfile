# A API (Django) numa imagem. Usada pelo `docker compose --profile completo`.
# Fica em docker/ para a Vercel não confundir o projeto com um container.
FROM python:3.13-slim

# Sem .pyc e com o log aparecendo na hora.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Primeiro só as dependências: se o código mudar e elas não, o Docker reaproveita esta camada.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==27.0.1

COPY . .

# Junta os arquivos estáticos (admin, Swagger) na imagem. A chave é falsa: só serve para o build.
RUN SECRET_KEY=so-para-o-build python manage.py collectstatic --noinput

# Não roda como root: se alguém invadir o processo, não manda na máquina.
RUN useradd --create-home balcao
USER balcao

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2"]
