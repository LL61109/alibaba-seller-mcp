#!/bin/sh
cd "$(dirname "$0")" || exit 1
/bin/sh ./start.sh --authorize
printf '\n按回车键退出'
read -r done
