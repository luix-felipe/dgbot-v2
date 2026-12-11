#!/usr/bin/env bash
# Sourced policy only: default stays CPU rendering for hosted CI. Native is an
# explicit host opt-in, not a robot backend, device setup or automatic fallback.
case "${DGBOT_CI_RENDERING-software}" in
  software) export LIBGL_ALWAYS_SOFTWARE=1 ;;
  native) unset LIBGL_ALWAYS_SOFTWARE ;;
  *) printf 'DGBOT_CI_RENDERING must be software or native.\n' >&2; return 2 ;;
esac
