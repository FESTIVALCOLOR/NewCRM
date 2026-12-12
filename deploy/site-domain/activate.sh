#!/bin/bash
# Включение домена festivalcolor.ru на сервере CRM.
# Запускается cron-ом каждые 15 минут (см. install.sh); безопасно запускать повторно.
#   1. Ждёт, пока festivalcolor.ru и www.festivalcolor.ru начнут указывать на этот сервер
#   2. Выпускает сертификат Let's Encrypt (nginx останавливается на ~15 секунд — так же,
#      как при плановом обновлении сертификата CRM)
#   3. Кладёт сертификат в nginx/ssl/site/ вместо заглушки
#   4. Переводит ссылки на фото сайта в базе с crm.festivalcolor.ru/beta/ на festivalcolor.ru
# Журнал: /var/log/site-domain-activate.log

set -u

APP_DIR=/opt/interior_studio
SERVER_IP=147.45.154.193
DOMAIN=festivalcolor.ru
DONE_MARK=$APP_DIR/deploy/site-domain/.activated
FAIL_MARK=/tmp/site-domain-activate.failed
LOG=/var/log/site-domain-activate.log

log() { echo "$(date '+%F %T') $*" >> "$LOG"; }

[ -f "$DONE_MARK" ] && exit 0

# После неудачной попытки ждём час: у Let's Encrypt лимит 5 неудачных проверок в час
if [ -f "$FAIL_MARK" ] && [ $(( $(date +%s) - $(stat -c %Y "$FAIL_MARK") )) -lt 3600 ]; then
  exit 0
fi

# Домен должен указывать на сервер у публичных DNS — их же видит Let's Encrypt
for host in $DOMAIN www.$DOMAIN; do
  for ns in 8.8.8.8 1.1.1.1 77.88.8.8; do
    ip=$(dig +short +time=5 +tries=1 A "$host" @"$ns" | tail -1)
    if [ "$ip" != "$SERVER_IP" ]; then
      exit 0
    fi
  done
done

# CRM не должна пропасть при смене DNS-серверов: без записи crm сертификат CRM не продлится
crm_ip=$(dig +short +time=5 +tries=1 A crm.$DOMAIN @8.8.8.8 | tail -1)
if [ "$crm_ip" != "$SERVER_IP" ]; then
  log "ВНИМАНИЕ: crm.$DOMAIN указывает на '$crm_ip' вместо $SERVER_IP — добавьте A-запись crm"
fi

log "DNS указывает на сервер, выпускаю сертификат"
if ! certbot certonly --standalone --non-interactive --agree-tos \
     --cert-name $DOMAIN -d $DOMAIN -d www.$DOMAIN \
     --pre-hook "docker stop crm_nginx" --post-hook "docker start crm_nginx" >> "$LOG" 2>&1; then
  log "Сертификат не выпущен, повтор через час"
  touch "$FAIL_MARK"
  exit 1
fi
rm -f "$FAIL_MARK"

RENEWED_LINEAGE=/etc/letsencrypt/live/$DOMAIN /etc/letsencrypt/renewal-hooks/deploy/copy-to-nginx.sh >> "$LOG" 2>&1

log "Перевожу ссылки на фото сайта на https://$DOMAIN/media/"
docker exec crm_postgres sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB" -v ON_ERROR_STOP=1' >> "$LOG" 2>&1 <<'SQL'
BEGIN;
UPDATE site_settings SET value = replace(value, 'https://crm.festivalcolor.ru/beta/media/', 'https://festivalcolor.ru/media/') WHERE value LIKE '%crm.festivalcolor.ru/beta/media/%';
UPDATE site_portfolio_images SET url = replace(url, 'https://crm.festivalcolor.ru/beta/media/', 'https://festivalcolor.ru/media/') WHERE url LIKE '%crm.festivalcolor.ru/beta/media/%';
UPDATE site_team_members SET photo_url = replace(photo_url, 'https://crm.festivalcolor.ru/beta/media/', 'https://festivalcolor.ru/media/') WHERE photo_url LIKE '%crm.festivalcolor.ru/beta/media/%';
UPDATE site_reviews SET avatar_url = replace(avatar_url, 'https://crm.festivalcolor.ru/beta/media/', 'https://festivalcolor.ru/media/') WHERE avatar_url LIKE '%crm.festivalcolor.ru/beta/media/%';
COMMIT;
SQL

touch "$DONE_MARK"
log "Готово: https://$DOMAIN/ работает на собственном сертификате"
