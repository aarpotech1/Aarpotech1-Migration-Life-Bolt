#!/bin/sh
# Build the omnidiag command-line tool from the spliced OmniDiag Storage
# library. Produces ./omnidiag next to this script.
set -eu
cd "$(dirname "$0")"
cc -I. -std=c11 -O2 -Wall -Wextra -Werror -o omnidiag core/storage.c omnidiag.c
echo "built: $(pwd)/omnidiag"
