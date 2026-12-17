#!/usr/bin/env bash
# Back a walled room up with restic onto a disk that may not be mounted, keeping a history.
#
# It runs as root, from its systemd unit, which shows it no home but the room's and gives it no
# network. What it prints goes to the journal, which the room's neighbours can read: restic's
# counts and snapshot ids and the source's own path. Any line of restic's that names a path under
# the source, such as an error on a file that vanished, is replaced by a mark, so no file's name
# reaches the journal, and no content ever does.
#
# When the disk is not mounted it writes nothing, says so, and the next night tries again. When a
# different volume is mounted there, whose filesystem UUID is not the one recorded, it refuses.
#
# Usage: room_backup.sh RESTIC REPOSITORY PASSWORD_FILE CACHE_DIR MOUNTPOINT DISK_UUID_FILE SOURCE
#   RESTIC          the restic binary
#   REPOSITORY      the repository's folder, on the backup disk
#   PASSWORD_FILE   the repository's password, in a file only root reads
#   CACHE_DIR       restic's cache, encrypted like the repository
#   MOUNTPOINT      where the backup disk is mounted; nothing is written unless it is mounted
#   DISK_UUID_FILE  a file holding the backup disk's filesystem UUID, as `findmnt -no UUID` gives it
#   SOURCE          the folder to back up
#
# Keeps the last 7 days, 5 weeks and 12 months. On Sundays it also checks the repository and
# reads a tenth of its data back.
# Exit: 0 backed up, or skipped with the disk not mounted; 1 a later stage failed or the volume is
# not the recorded one; 2 a wrong call; otherwise restic's own code, 3 meaning a snapshot was made
# without some files, which the unit reports as a failure on purpose, as an alarm.
set -uo pipefail

if [ "$#" -ne 7 ]; then
  echo "usage: room_backup.sh RESTIC REPOSITORY PASSWORD_FILE CACHE_DIR MOUNTPOINT DISK_UUID_FILE SOURCE" >&2
  exit 2
fi
restic=$1 repository=$2 password_file=$3 cache_dir=$4 mount_point=$5 uuid_file=$6 source=${7%/}

if ! mountpoint -q -- "$mount_point"; then
  echo "backup: the disk is not mounted at $mount_point; tonight's backup waits for the next night"
  exit 0
fi
expected=$(cat -- "$uuid_file" 2> /dev/null) || expected=
mounted=$(findmnt -no UUID -- "$mount_point" 2> /dev/null) || mounted=
if [ -z "$expected" ]; then
  echo "backup: no UUID is recorded for the backup disk in $uuid_file; nothing written"
  exit 1
fi
if [ -z "$mounted" ]; then
  echo "backup: no UUID could be read for the volume at $mount_point; nothing written"
  exit 1
fi
if [ "$mounted" != "$expected" ]; then
  echo "backup: the volume at $mount_point is not the recorded backup disk; nothing written"
  exit 1
fi
case $repository in
  "$mount_point"/*) ;;
  *) echo "backup: the repository is not on the disk at $mount_point; nothing written" >&2
     exit 2 ;;
esac

export RESTIC_REPOSITORY=$repository RESTIC_PASSWORD_FILE=$password_file RESTIC_CACHE_DIR=$cache_dir

# Runs restic with its arguments and prints its output, every line that names a path under the
# source replaced whole, since a name may hold spaces or colons; returns restic's own code.
run_restic() {
  "$restic" "$@" 2>&1 | UNDER="$source/" awk \
    'index($0, ENVIRON["UNDER"]) { print "restic: (a line naming a path under the source)"; next } { print }'
  return "${PIPESTATUS[0]}"
}

run_restic backup --one-file-system --tag room "$source"
status=$?
if [ "$status" -ne 0 ] && [ "$status" -ne 3 ]; then
  echo "backup: restic backup failed with exit $status; no snapshot was made"
  exit "$status"
fi
if [ "$status" -eq 3 ]; then
  echo "backup: some files could not be read; the snapshot was made without them"
fi

if ! run_restic forget --tag room --keep-daily 7 --keep-weekly 5 --keep-monthly 12 --prune; then
  echo "backup: forgetting old snapshots failed; the new snapshot stands"
  exit 1
fi

if [ "$(date +%u)" = 7 ]; then
  if ! run_restic check --read-data-subset=10%; then
    echo "backup: the weekly check found a problem in the repository"
    exit 1
  fi
fi
exit "$status"
