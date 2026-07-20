#!/usr/bin/env bash

set -Eeuo pipefail

readonly SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly WS_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
readonly ROS_DISTRO_NAME="${DGBOT_ROS_DISTRO:-jazzy}"
readonly ROS_SETUP="/opt/ros/${ROS_DISTRO_NAME}/setup.bash"

usage() {
  cat <<'EOF'
Usage: ./tools/ws.bash <command> [colcon arguments]

Commands:
  doctor       Inspect workspace and ROS dependencies without changing state.
  list         List local ROS packages in topological order.
  build        Build the workspace with symlink install.
  test         Run workspace tests and print the complete result.
  docs         Check local links in Markdown documentation.
  diagram      Regenerate the architecture SVG and PNG.
EOF
}

source_ros() {
  if [[ ! -f "${ROS_SETUP}" ]]; then
    echo "ERROR: ROS setup not found: ${ROS_SETUP}" >&2
    return 1
  fi

  # ROS setup scripts may inspect variables before defining them.
  set +u
  # shellcheck disable=SC1090
  source "${ROS_SETUP}"
  set -u
}

status_word() {
  if "$@" >/dev/null 2>&1; then
    printf 'OK'
  else
    printf 'MISSING'
  fi
}

doctor() {
  local missing_commands=0
  local missing_ros_packages=0
  local command_name
  local package_name
  local profile

  cd "${WS_ROOT}"

  echo "DGBOT workspace doctor"
  echo "workspace : ${WS_ROOT}"
  echo "branch    : $(git branch --show-current 2>/dev/null || printf 'not-a-git-repository')"
  echo "ROS setup : ${ROS_SETUP}"
  echo

  echo "Host commands"
  for command_name in git python3 colcon ros2; do
    printf '  %-12s %s\n' "${command_name}" "$(status_word command -v "${command_name}")"
    if ! command -v "${command_name}" >/dev/null 2>&1; then
      missing_commands=1
    fi
  done
  printf '  %-12s %s (needed only to regenerate diagrams)\n' \
    dot "$(status_word command -v dot)"
  printf '  %-12s %s (needed only to install system dependencies)\n' \
    rosdep "$(status_word command -v rosdep)"
  echo

  if (( missing_commands )); then
    echo "ROS package checks skipped because a required host command is missing."
    return 1
  fi

  source_ros

  echo "Local packages"
  colcon --log-base /dev/null list --names-only | sed 's/^/  - /'
  echo

  echo "External ROS packages"
  while read -r profile package_name; do
    printf '  %-10s %-34s %s\n' \
      "${profile}" "${package_name}" \
      "$(status_word ros2 pkg prefix "${package_name}")"
    if ! ros2 pkg prefix "${package_name}" >/dev/null 2>&1; then
      missing_ros_packages=1
    fi
  done <<'EOF'
base ament_cmake
base robot_state_publisher
base rviz2
base xacro
sim nav2_bringup
sim robot_localization
sim ros_gz_bridge
sim ros_gz_sim
sim slam_toolbox
sensors realsense2_camera
control controller_manager
control hardware_interface
control mecanum_drive_controller
EOF
  echo

  echo "Git state"
  git status --short --branch
  echo

  if git remote get-url --push legacy >/dev/null 2>&1; then
    printf 'legacy push URL: %s\n' "$(git remote get-url --push legacy)"
  fi

  if (( missing_ros_packages )); then
    echo
    echo "RESULT: workspace structure is visible, but one or more runtime dependencies are missing."
    echo "Install them with rosdep as documented in README.md, then run doctor again."
    return 2
  fi

  echo
  echo "RESULT: required commands and declared runtime profiles are available."
}

build_workspace() {
  cd "${WS_ROOT}"
  source_ros
  colcon build --symlink-install "$@"
}

test_workspace() {
  local test_status=0
  local test_result_base

  cd "${WS_ROOT}"
  source_ros

  test_result_base="$(mktemp -d /tmp/dgbot-v2-test-results.XXXXXX)"
  echo "Test results: ${test_result_base}"

  colcon test \
    --test-result-base "${test_result_base}" \
    --return-code-on-test-failure \
    "$@" || test_status=$?
  colcon test-result \
    --test-result-base "${test_result_base}" \
    --verbose || test_status=$?

  return "${test_status}"
}

check_documentation() {
  cd "${WS_ROOT}"
  python3 "${WS_ROOT}/tools/check_docs.py" "$@"
}

render_diagram() {
  local source_file="${WS_ROOT}/docs/architecture/amr_architecture_overview.dot"
  local svg_file="${WS_ROOT}/docs/architecture/amr_architecture_overview.svg"
  local png_file="${WS_ROOT}/docs/architecture/amr_architecture_overview.png"

  cd "${WS_ROOT}"

  if ! command -v dot >/dev/null 2>&1; then
    echo "ERROR: Graphviz 'dot' was not found." >&2
    return 1
  fi

  dot -Tsvg "${source_file}" -o "${svg_file}"
  dot -Tpng -Gdpi=160 "${source_file}" -o "${png_file}"

  echo "Generated:"
  echo "  ${svg_file}"
  echo "  ${png_file}"
}

main() {
  local command="${1:-}"

  if [[ -z "${command}" ]]; then
    usage
    return 1
  fi
  shift

  case "${command}" in
    doctor)
      doctor "$@"
      ;;
    list)
      cd "${WS_ROOT}"
      colcon --log-base /dev/null list "$@"
      ;;
    build)
      build_workspace "$@"
      ;;
    test)
      test_workspace "$@"
      ;;
    docs)
      check_documentation "$@"
      ;;
    diagram)
      render_diagram "$@"
      ;;
    help|-h|--help)
      usage
      ;;
    *)
      echo "ERROR: unknown command '${command}'." >&2
      usage >&2
      return 1
      ;;
  esac
}

main "$@"
