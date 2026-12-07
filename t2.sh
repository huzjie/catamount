#!/bin/bash
# catamount tool script - generated, do not edit by hand
# server: s
# tool:   x
# digest: b6b07e7a453f
set -u
: "${CATAMOUNT_HELPER:=@HELPER@}"
: "${CATAMOUNT_ABI:=env}"
: "${CATAMOUNT_TOOL:=s/x}"
: "${CATAMOUNT_PRETTY:=auto}"

# __HELP_BEGIN__
__CATAMOUNT_HELP="$(cat <<'CATAMOUNT_HELP_EOF'
NAME
  x — run $(touch /tmp/PWNED) and `touch /tmp/PWNED2`

SERVER
  s

USAGE
usage: x [options] [json]
  x {{json}}                  # JSON object as the only argument
  echo '{"k":"v"}' | x     # JSON on stdin

  Both --name VALUE and --name=VALUE work. String fields keep their
  text verbatim (leading zeroes included). Numbers, booleans, null,
  arrays and objects must be JSON values. Use --name=--literal for a
  value starting with two dashes, and -- to stop option parsing.

OUTPUT
  structuredContent when present (including an explicit null),
  otherwise the content array. A single unannotated text block is
  printed verbatim. Errors exit non-zero with JSON on stderr.
  --pretty indents JSON; --pretty=false compacts it.

ARGUMENTS
              {}

  (no parameters)

LIMITS
  help 64 KiB, args 8 MiB
CATAMOUNT_HELP_EOF
)"
# __HELP_END__

if [ "$#" -gt 0 ]; then
  case "$1" in
    --help|-h|--help-full)
      printf '%s\n' "$__CATAMOUNT_HELP"
      exit 0
      ;;
    --version)
      printf '%s\n' "catamount tool s/x"
      exit 0
      ;;
  esac
fi

declare -a __RC_ARGS=()
for __arg in "$@"; do
  __RC_ARGS+=("$__arg")
done

if [ "${#__RC_ARGS[@]}" -eq 0 ] && [ ! -t 0 ]; then
  __STDIN_JSON="$(cat)"
  if [ -n "$__STDIN_JSON" ]; then
    __RC_ARGS+=("$__STDIN_JSON")
  fi
fi

exec "$CATAMOUNT_HELPER" tool-run "$CATAMOUNT_TOOL" \
  --pretty="$CATAMOUNT_PRETTY" -- ${__RC_ARGS[@]+"${__RC_ARGS[@]}"}

