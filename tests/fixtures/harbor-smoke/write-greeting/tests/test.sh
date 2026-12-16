#!/bin/sh
set -eu
mkdir -p /logs/verifier
if grep -Fxq 'hello from Harbor' /app/greeting.txt 2>/dev/null; then
    printf '1\n' > /logs/verifier/reward.txt
else
    printf '0\n' > /logs/verifier/reward.txt
fi
