#!/usr/bin/env bash
# Деплой статики на прод. Адрес сервера и логин берутся из site/.deploy.env,
# который не коммитится, поэтому реальный хост не попадает в git.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ -f .deploy.env ]]; then
  # shellcheck disable=SC1091
  source .deploy.env
fi

if [[ -z "${DEPLOY_TARGET:-}" ]]; then
  echo "DEPLOY_TARGET не задан: скопируйте .deploy.env.example в .deploy.env и укажите цель rsync." >&2
  exit 1
fi

rsync -az --delete dist/ "$DEPLOY_TARGET"
