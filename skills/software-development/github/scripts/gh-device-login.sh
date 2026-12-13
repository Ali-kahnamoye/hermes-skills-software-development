#!/usr/bin/env bash
# TTY-free gh login: GitHub OAuth device flow. The token is never echoed and never appears in argv.
# Usage: bash gh-device-login.sh [scopes]        default: repo,read:org,gist,workflow
#
# Run it as a BACKGROUND process (terminal background=true, notify=true) and relay the printed code
# to the user immediately — the code expires in 15 min and polling alone can run for 50.
set -uo pipefail

CLIENT_ID=178c6fc778ccc68e1d6a        # the gh CLI's public OAuth client id
SCOPES="${1:-repo,read:org,gist,workflow}"
export PATH="$PATH:${LOCALAPPDATA:-$HOME/AppData/Local}/Programs/gh/bin"

RESP=$(curl -s -X POST -H "Accept: application/json" \
  -d "client_id=${CLIENT_ID}&scope=${SCOPES}" https://github.com/login/device/code)

DEVICE_CODE=$(printf '%s' "$RESP" | sed 's/.*"device_code":"\([^"]*\)".*/\1/')
USER_CODE=$(printf '%s' "$RESP" | sed 's/.*"user_code":"\([^"]*\)".*/\1/')
INTERVAL=$(printf '%s' "$RESP" | sed 's/.*"interval":\([0-9]*\).*/\1/'); INTERVAL=${INTERVAL:-5}
{ [ -n "$DEVICE_CODE" ] && [ "$DEVICE_CODE" != "$RESP" ]; } || { echo "NO_DEVICE_CODE: $RESP"; exit 1; }

echo "CODE: $USER_CODE"
echo "URL:  https://github.com/login/device"
echo "(expires in ~15 min, polling every ${INTERVAL}s)"

FAILS=0
for _ in $(seq 1 200); do
  sleep "$INTERVAL"
  POLL=$(curl -sS -m 20 -X POST -H "Accept: application/json" \
    -d "client_id=${CLIENT_ID}&device_code=${DEVICE_CODE}&grant_type=urn:ietf:params:oauth:grant-type:device_code" \
    https://github.com/login/oauth/access_token 2>&1)
  # Iran networks drop connections mid-flow: retry transient failures instead of dying on them.
  case "$POLL" in
    *curl*) FAILS=$((FAILS + 1)); echo "poll_error=$FAILS"; [ "$FAILS" -ge 8 ] && { echo NETWORK_STUCK; exit 1; }; continue ;;
    "")     FAILS=$((FAILS + 1)); echo "poll_empty=$FAILS"; [ "$FAILS" -ge 8 ] && { echo NETWORK_STUCK; exit 1; }; continue ;;
  esac
  case "$POLL" in
    *access_token*)
      TOKEN=$(printf '%s' "$POLL" | sed 's/.*"access_token":"\([^"]*\)".*/\1/')
      if printf '%s' "$TOKEN" | timeout 40 gh auth login --with-token; then echo GH_LOGIN_OK; else echo GH_LOGIN_FAILED; fi
      unset TOKEN
      gh auth setup-git
      gh auth status
      git config --global init.defaultBranch main
      GH_LOGIN=$(gh api user --jq '.login')
      GH_ID=$(gh api user --jq '.id')
      GH_NAME=$(gh api user --jq '.name // .login')
      GH_EMAIL=$(gh api user --jq '.email // empty')
      case "$GH_EMAIL" in ""|null) GH_EMAIL="${GH_ID}+${GH_LOGIN}@users.noreply.github.com" ;; esac
      git config --global user.name "$GH_NAME"
      git config --global user.email "$GH_EMAIL"
      echo "IDENTITY: $GH_NAME <$GH_EMAIL>"
      echo LOGIN_COMPLETE
      exit 0 ;;
    *authorization_pending*) FAILS=0 ;;
    *slow_down*) FAILS=0; INTERVAL=$((INTERVAL + 5)) ;;
    *expired_token*) echo CODE_EXPIRED; exit 1 ;;
    *access_denied*) echo USER_DENIED; exit 1 ;;
    *bad_verification_code*) echo CODE_INVALID; exit 1 ;;
    *) echo "UNEXPECTED: $POLL"; exit 1 ;;
  esac
done
echo TIMEOUT_WAITING_FOR_USER
exit 1
