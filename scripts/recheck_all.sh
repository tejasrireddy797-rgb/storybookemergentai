#!/bin/bash
TOKEN=$(curl -s -X POST http://localhost:8001/api/auth/login -H 'Content-Type: application/json' -d '{"email":"demo@storieswewrote.com","password":"DemoPass123!"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
for BOOK in 6af734bd960a7e077fb64f7e 6af5dad7e086c7017c16eaa6 6af51ed711c038d2adddfed7 6af5f02904682bc270654660 6af51a1f7932796d47a71464 6af5dda625143d70116cc841; do
  echo "=== recheck $BOOK"
  curl -s -X POST "http://localhost:8001/api/storybooks/$BOOK/recheck-illustrations" -H "Authorization: Bearer $TOKEN"
  echo
  # wait until not generating
  for i in $(seq 1 60); do
    sleep 10
    ST=$(curl -s "http://localhost:8001/api/storybooks/$BOOK" -H "Authorization: Bearer $TOKEN" | python3 -c 'import sys,json;print(json.load(sys.stdin).get("status"))')
    if [ "$ST" != "generating" ]; then echo "  -> $ST"; break; fi
  done
done
echo ALL DONE
