#!/bin/sh
# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
#
# Writes CHANGELOG.md from docs/release-notes/vX.Y.Z.md (newest first). Called by
# scripts/release.sh. CHANGELOG.md stays for setup.sh up to v1.27.0, which reads
# "Beim Update beachten" from it, and as a single page of all changes.
set -eu
cd "$(dirname "$0")/.."
{
  printf '# Änderungen\n\n'
  printf 'Erzeugt aus [docs/release-notes/](docs/release-notes/) von `scripts/changelog.sh` – nicht von Hand ändern.\n'
  printf 'Versionen nach `HAUPT.NEBEN.FIX` (siehe README „Entwicklung → Release“). Je Release: was neu ist und was beim\n'
  printf 'Update von Hand zu tun ist. Updates selbst: README „Update“.\n'
  for f in $(ls docs/release-notes/v*.md | sed 's|.*/v||; s|\.md$||' | sort -t. -k1,1nr -k2,2nr -k3,3nr); do
    printf '\n'
    sed -e '1s/^# Ladefalke \([0-9.]*\) – /## v\1 – /' -e '2,$s/^## /### /' "docs/release-notes/v$f.md"
  done
} >CHANGELOG.md.neu
mv CHANGELOG.md.neu CHANGELOG.md
