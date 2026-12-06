#!/bin/bash
set -euo pipefail
# The official image has Bash but deliberately has no curl/wget.
exec 3<>/dev/tcp/127.0.0.1/9000
printf 'GET /health/ready HTTP/1.0\r\nHost: localhost\r\nConnection: close\r\n\r\n' >&3
IFS= read -r -t 4 status <&3
exec 3<&- 3>&-
[[ "$status" == HTTP/1.?\ 200\ * ]]
