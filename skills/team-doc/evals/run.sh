#!/usr/bin/env bash
# Checks of build.py: the templates pass, a refresh changes nothing, a bad page fails with every defect named.
set -u
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); fail=0
for t in templates/*.html; do
  python3 build.py "$t" "$tmp/$(basename "$t")" >/dev/null || { echo "FAIL template $t"; fail=1; }
  if grep -q 'class="stack' "$t"; then grep -q '<td[^>]*data-label-uk="' "$tmp/$(basename "$t")" || { echo "FAIL no static stack labels $t"; fail=1; }; fi
  cp "$tmp/$(basename "$t")" "$tmp/again.html"
  python3 build.py "$tmp/again.html" >/dev/null && cmp -s "$tmp/again.html" "$tmp/$(basename "$t")" || { echo "FAIL refresh $t"; fail=1; }
done
out=$(python3 build.py evals/bad.html "$tmp/bad.html"); code=$?
[ $code -eq 1 ] || { echo "FAIL bad.html exit $code"; fail=1; }
[ ! -e "$tmp/bad.html" ] || { echo "FAIL bad.html was written"; fail=1; }
for want in 'exactly the radio inputs #lang-en and #lang-uk' '<html lang> must be en or uk' 'has no uk pair' 'source without a link in <p class="src">' 'source without a link in <li' 'needs rel="noopener"' '<link> loads a remote file' 'links to a repository file'; do
  grep -qF "$want" <<<"$out" || { echo "FAIL missing: $want"; fail=1; }
done
rm -rf "$tmp"
[ $fail -eq 0 ] && echo "all checks pass"
exit $fail
