#!/bin/sh
cd "$(dirname "$0")" || exit 1
/bin/sh ./start.sh --reauthorize
status=$?
printf '\n按回车键退出'
read -r done
exit "$status"
