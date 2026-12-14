#!/bin/bash
# One-time, per Mac: create a self-signed code-signing certificate "Meeting Copilot Local" in the login keychain.
# Builds signed with it keep the same identity, so macOS keeps the app's Screen Recording / Input Monitoring
# permissions across rebuilds. Use it with:  export APPLE_SIGNING_IDENTITY="Meeting Copilot Local"
# (Public releases are signed ad hoc; this certificate is only for your own machine and is never shared.)
set -euo pipefail
NAME="Meeting Copilot Local"
KC="$HOME/Library/Keychains/login.keychain-db"
if security find-identity -v -p codesigning | grep -q "\"$NAME\""; then
  echo "✓ \"$NAME\" already exists"; exit 0
fi
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/cert.cnf" <<CNF
[req]
distinguished_name = dn
x509_extensions = ext
prompt = no
[dn]
CN = $NAME
[ext]
basicConstraints = critical, CA:false
keyUsage = critical, digitalSignature
extendedKeyUsage = critical, codeSigning
CNF
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -config "$TMP/cert.cnf" -keyout "$TMP/key.pem" -out "$TMP/cert.pem" 2>/dev/null
PASS="$(openssl rand -hex 16)"
openssl pkcs12 -export -legacy -inkey "$TMP/key.pem" -in "$TMP/cert.pem" -name "$NAME" -out "$TMP/id.p12" -passout "pass:$PASS" 2>/dev/null \
  || openssl pkcs12 -export -inkey "$TMP/key.pem" -in "$TMP/cert.pem" -name "$NAME" -out "$TMP/id.p12" -passout "pass:$PASS"
security import "$TMP/id.p12" -k "$KC" -P "$PASS" -T /usr/bin/codesign >/dev/null
echo "macOS will now ask for your password once, to trust this certificate for code signing…"
security add-trusted-cert -r trustRoot -p codeSign -k "$KC" "$TMP/cert.pem"
security find-identity -v -p codesigning | grep -q "\"$NAME\"" && echo "✓ created \"$NAME\"" || { echo "✗ not usable for code signing"; exit 1; }
