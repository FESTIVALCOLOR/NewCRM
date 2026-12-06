#!/bin/bash
# Хук certbot (renewal-hooks/deploy): копирует обновлённый сертификат в папку nginx.
# Копия этого файла лежит на сервере в /etc/letsencrypt/renewal-hooks/deploy/copy-to-nginx.sh
# RENEWED_LINEAGE задаёт certbot — путь к обновлённому сертификату.
APP_DIR=/opt/interior_studio

case "$RENEWED_LINEAGE" in
  */festivalcolor.ru)
    mkdir -p $APP_DIR/nginx/ssl/site
    cp "$RENEWED_LINEAGE/fullchain.pem" "$RENEWED_LINEAGE/privkey.pem" $APP_DIR/nginx/ssl/site/
    # Мягкая перезагрузка: сертификаты перечитываются, открытые соединения (VPN) не рвутся
    docker exec crm_nginx nginx -s reload
    ;;
  *)
    cp /etc/letsencrypt/live/crm.festivalcolor.ru/fullchain.pem $APP_DIR/nginx/ssl/
    cp /etc/letsencrypt/live/crm.festivalcolor.ru/privkey.pem $APP_DIR/nginx/ssl/
    cd $APP_DIR && docker-compose restart nginx
    # Restart CRM monitor to reload SSL cert
    systemctl restart crm-monitor
    ;;
esac
