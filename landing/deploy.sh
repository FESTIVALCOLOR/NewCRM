#!/usr/bin/env bash
# Сборка и выкладка сайта на сервер
# Использование: bash landing/deploy.sh
#
# npm run build собирает сразу две версии:
#   dist/       — основной сайт https://festivalcolor.ru/ (base=/)
#   dist/beta/  — превью https://crm.festivalcolor.ru/beta/ (base=/beta/)
# nginx читает файлы с диска — перезагружать его не нужно.

set -e

cd "$(dirname "$0")"

echo "Сборка сайта (корень + /beta/)"
npm run build

echo "Копирую dist на сервер..."
# Без --delete: открытые у посетителей вкладки запрашивают старые файлы с хешем в имени,
# их удаление ломает переходы по страницам. media/ (фото сайта) есть только на сервере.
tar -C dist --exclude='./media' --exclude='./beta/media' -czf - . \
  | ssh timeweb "tar -C /opt/interior_studio/landing/dist -xzf - --no-same-owner"

echo "Сайт выложен:"
echo "   → https://festivalcolor.ru/"
echo "   → https://crm.festivalcolor.ru/beta/ (превью)"
