#!/usr/bin/env bash
# Mirror a read-only rclone remote into a walled room, and tell the journal what changed.
#
# It runs as the room's user, from its systemd unit. rclone keeps its own log inside the room,
# with every name. What this script prints goes to the journal, which the room's neighbours can
# read. So it prints names and counts, never a content, and a path that matches the shut pattern
# is only counted.
#
# Usage: room_mirror.sh RCLONE CONFIG REMOTE DEST STATE SHUT_PATTERN MAX_DELETE
#   RCLONE        the rclone binary
#   CONFIG        rclone's config file, inside the room
#   REMOTE        the remote and its path, such as `name:`
#   DEST          the mirror's folder, inside the room
#   STATE         a folder inside the room for rclone's log and the last report
#   SHUT_PATTERN  an extended regular expression, matched without regard to case; a path it
#                 matches is counted, never named. A pattern that matches the empty string
#                 hides every path.
#   MAX_DELETE    the most files one run may delete; past it, rclone stops and deletes no more
#
# Exit: rclone's own code, so that the unit fails when the copy fails; 2 on a wrong call.
set -uo pipefail
# The shut pattern's letters and accents are matched as characters, whatever the caller's locale.
export LC_ALL=C.UTF-8

if [ "$#" -ne 7 ]; then
  echo "usage: room_mirror.sh RCLONE CONFIG REMOTE DEST STATE SHUT_PATTERN MAX_DELETE" >&2
  exit 2
fi
rclone=$1 config=$2 remote=$3 dest=$4 state=$5 shut=$6 max_delete=$7

# A pattern grep cannot read would match nothing and name every shut path: refuse it.
grep -Eq -- "$shut" <<< ''
if [ "$?" -eq 2 ]; then
  echo "room_mirror.sh: the shut pattern is not a valid extended regular expression" >&2
  exit 2
fi

umask 077
mkdir -p -- "$dest" "$state" || exit 2
report=$state/last-report.txt
log=$state/rclone.log
: > "$report" || exit 2
log_start=$(stat -c %s -- "$log" 2>/dev/null || echo 0)

"$rclone" --config "$config" sync "$remote" "$dest" \
  --fast-list --max-delete "$max_delete" --combined "$report" \
  --log-file "$log" --log-level INFO \
  --log-file-max-size 5M --log-file-max-backups 3 --stats 0
status=$?

# The report has one line per path: `= same`, `+ new`, `* changed`, `- gone from the remote`
# (deleted here, unless an error or the limit stopped it) and `! an error`; a path may show
# twice, once with `!`.
new=0 changed=0 gone=0 errors=0 shut_count=0
while IFS= read -r line; do
  mark=${line:0:1}
  path=${line:2}
  case $mark in
    '+') new=$((new + 1)) ;;
    '*') changed=$((changed + 1)) ;;
    '-') gone=$((gone + 1)) ;;
    '!') errors=$((errors + 1)) ;;
    *) continue ;;
  esac
  if grep -Eqi -- "$shut" <<< "$path"; then
    shut_count=$((shut_count + 1))
  else
    printf '%s %s\n' "$mark" "$path"
  fi
done < "$report"

# When the copy failed, the run's last errors, so that the journal says why; a line that names
# a shut path is replaced by a mark.
if [ "$status" -ne 0 ] && [ -f "$log" ]; then
  tail -c +"$((log_start + 1))" -- "$log" | grep -E 'ERROR|CRITICAL' | tail -n 5 |
    while IFS= read -r line; do
      if grep -Eqi -- "$shut" <<< "$line"; then
        echo "error: (a line naming a shut path)"
      else
        printf 'error: %s\n' "$line"
      fi
    done
fi

echo "mirror: $new new, $changed changed, $gone gone from the remote, $errors errors;" \
  "$shut_count under shut names, counted and not named; rclone exit $status"
exit "$status"
