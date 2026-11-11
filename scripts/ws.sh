#!/usr/bin/env bash
# Makefile orchestration only. Production nodes remain C++; launches remain Python.
# Physical profiles fail before loading ROS. Keep commissioning synthetic and
# preserve launch preflight/locks; these aliases are not industrial permissions.
set -eo pipefail

ws_repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$ws_repo"
fail() { printf 'Erro: %s\n' "$*" >&2; exit 2; }
need() { command -v "$1" >/dev/null || fail "Ferramenta ausente: $1"; }
load_ros() {
  local setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
  [[ -f "$setup" ]] || fail "Ambiente ROS ausente: $setup"
  source "$setup"
  [[ "${ROS_DISTRO:-}" == jazzy ]] || fail 'Este workspace exige ROS 2 Jazzy.'
}
load_overlay() {
  local overlay="${OVERLAY:-install/setup.bash}"
  [[ -f "$overlay" ]] || fail "Overlay ausente: $overlay. Execute make build (ou informe OVERLAY)."
  source "$overlay"
  [[ "${ROS_DISTRO:-}" == jazzy ]] || fail 'Overlay incompatível com Jazzy.'
}
lock_build() {
  need flock
  mkdir -p "$ws_repo/artifacts"
  exec 9>"$ws_repo/artifacts/.workspace.lock"
  flock -n 9 || fail 'Build/test local já em execução neste workspace.'
}
packages() {
  ws_packages=()
  read -r -a ws_packages <<< "${PACKAGES:-}"
  for package in "${ws_packages[@]}"; do
    [[ "$package" =~ ^[a-z][a-z0-9_]*$ ]] || fail "Nome de pacote inválido: $package"
  done
}

[[ $# == 1 ]] || fail 'Uso interno: bash scripts/ws.sh <alvo>; consulte make help.'
ws_action="$1"
case "$ws_action" in
  real|hybrid|real-sensors)
    fail 'Perfil físico não liberado. Sprints 13/14 e gates físicos continuam pendentes.' ;;
  ci|ci-build|ci-static|ci-mock|ci-motion-sim|ci-simulation)
    # CI owns its underlay, overlay, evidence and locking. Do not reimplement it.
    if [[ "$ws_action" == ci ]]; then
      for gate in build static mock; do bash "$ws_repo/scripts/ci.sh" "$gate"; done
    else
      bash "$ws_repo/scripts/ci.sh" "${ws_action#ci-}"
    fi
    exit 0 ;;
  doctor|list|build|test|test-results|status|health|shutdown) ;;
  description|base|sim|localization|slam|navigation|mission)
    ws_backend=sim
    [[ "$ws_action" != description ]] || ws_backend=mock
    [[ "$ws_action" != base ]] || ws_backend="${BACKEND:-mock}"
    [[ "$ws_backend" == mock || "$ws_backend" == sim ]] || fail 'BACKEND deve ser mock ou sim; sem acesso físico.'
    [[ -z "${BACKEND:-}" || "$BACKEND" == "$ws_backend" ]] || fail "BACKEND incompatível com $ws_action: $BACKEND"
    for ws_flag in GUI HEADLESS RVIZ AUTO_ARM; do
      ws_value="${!ws_flag}"
      [[ -z "$ws_value" || "$ws_value" == true || "$ws_value" == false ]] || fail "$ws_flag deve ser true ou false."
    done ;;
  commissioning)
    [[ -z "${BACKEND:-}" || "$BACKEND" == mock ]] || fail 'Commissioning deste atalho é exclusivamente sintético.' ;;
  sensors-offline|sensors-replay|autonomy-offline)
    [[ -z "${BACKEND:-}" ]] || fail 'Bancada offline de sensores não seleciona backend de movimento.'
    [[ "${ROS_DOMAIN_ID:-}" =~ ^[0-9]+$ ]] &&
      ((10#${ROS_DOMAIN_ID} >= 1 && 10#${ROS_DOMAIN_ID} <= 232)) || fail 'Informe ROS_DOMAIN_ID exclusivo de 1 a 232 para a bancada offline.'
    [[ -z "${ROS_AUTOMATIC_DISCOVERY_RANGE:-}" || "$ROS_AUTOMATIC_DISCOVERY_RANGE" == LOCALHOST ]] || fail 'Bancada offline exige discovery LOCALHOST.'
    [[ -z "${ROS_LOCALHOST_ONLY:-}" ]] || fail 'Remova ROS_LOCALHOST_ONLY e use ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST.'
    export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
    [[ "$ws_action" != sensors-replay || -n "${BAG:-}" ]] || fail 'Informe BAG com diretório de fixture sintética validada.' ;;
  *) fail "Alvo desconhecido: $ws_action" ;;
esac

load_ros
case "$ws_action" in
  doctor)
    printf 'ROS_DISTRO=%s\n' "$ROS_DISTRO"
    for tool in make python3 colcon ros2 xacro flock; do need "$tool"; command -v "$tool"; done
    if command -v gz >/dev/null; then command -v gz; else printf 'Gazebo CLI não encontrado (opcional para mock).\n'; fi
    if [[ -f "${OVERLAY:-install/setup.bash}" ]]; then
      printf 'Overlay disponível: %s\n' "${OVERLAY:-install/setup.bash}"
    else printf 'Overlay ainda não compilado; execute make build.\n'; fi
    exit 0 ;;
  list) need colcon; exec colcon list --base-paths "$ws_repo/src" ;;
  build)
    need colcon; packages
    case "${BUILD_TYPE:-RelWithDebInfo}" in
      Debug|Release|RelWithDebInfo|MinSizeRel) ;;
      *) fail 'BUILD_TYPE deve ser Debug, Release, RelWithDebInfo ou MinSizeRel.' ;;
    esac
    ws_selection=()
    if ((${#ws_packages[@]})); then ws_selection=(--packages-up-to "${ws_packages[@]}"); fi
    lock_build
    exec colcon build --base-paths "$ws_repo/src" --build-base "$ws_repo/build" \
      --install-base "$ws_repo/install" --symlink-install "${ws_selection[@]}" \
      --cmake-args "-DCMAKE_BUILD_TYPE=${BUILD_TYPE:-RelWithDebInfo}" -DBUILD_TESTING=ON ;;
  test|test-results)
    need colcon
    compgen -G "$ws_repo/build/*/CTestTestfile.cmake" >/dev/null || fail 'Nenhum build de testes encontrado; execute make build.'
    lock_build
    if [[ "$ws_action" == test-results ]]; then exec colcon test-result --test-result-base "$ws_repo/build" --verbose; fi
    load_overlay; packages
    ws_selection=()
    if ((${#ws_packages[@]})); then ws_selection=(--packages-select "${ws_packages[@]}"); fi
    ws_status=0
    colcon test --base-paths "$ws_repo/src" --build-base "$ws_repo/build" \
      --install-base "$ws_repo/install" --executor sequential --return-code-on-test-failure \
      "${ws_selection[@]}" || ws_status=$?
    colcon test-result --test-result-base "$ws_repo/build" --verbose || ws_status=$?
    exit "$ws_status" ;;
esac

need ros2
case "$ws_action" in
  status) ros2 node list; exec ros2 topic list -t ;;
  health) exec ros2 service call /system/health std_srvs/srv/Trigger '{}' ;;
  shutdown) exec ros2 service call /system/shutdown std_srvs/srv/Trigger '{}' ;;
esac
load_overlay
if [[ "$ws_action" == autonomy-offline ]]; then
  ws_autonomy_prefix="$(ros2 pkg prefix dgbot_navigation)" || fail 'dgbot_navigation ausente no overlay.'
  [[ -f "$ws_autonomy_prefix/share/dgbot_navigation/launch/autonomy_offline.launch.py" ]] || fail 'Launch offline de autonomia ausente; recompile dgbot_navigation.'
  exec ros2 launch dgbot_navigation autonomy_offline.launch.py
fi
if [[ "$ws_action" == sensors-offline || "$ws_action" == sensors-replay ]]; then
  ws_sensor_launch=sensors_offline
  ws_sensor_arguments=()
  if [[ "$ws_action" == sensors-replay ]]; then
    ws_sensor_launch=replay_sensors
    ws_sensor_arguments=("bag:=$BAG")
  fi
  ws_sensor_prefix="$(ros2 pkg prefix dgbot_sensors)" || fail 'dgbot_sensors ausente no overlay.'
  [[ -f "$ws_sensor_prefix/share/dgbot_sensors/launch/$ws_sensor_launch.launch.py" ]] || fail 'Launch offline de sensores ausente; recompile dgbot_sensors.'
  exec ros2 launch dgbot_sensors "$ws_sensor_launch.launch.py" "${ws_sensor_arguments[@]}"
fi
ws_prefix="$(ros2 pkg prefix dgbot_bringup)" || fail 'dgbot_bringup não encontrado no overlay selecionado.'
ws_launch="$ws_action"
[[ "$ws_action" != mission ]] || ws_launch=navigation
[[ -f "$ws_prefix/share/dgbot_bringup/launch/$ws_launch.launch.py" ]] || fail "Launch ausente: $ws_launch.launch.py"
if [[ "$ws_action" == commissioning ]]; then
  # No arbitrary launch arguments: this alias cannot switch to physical_tcp.
  exec ros2 launch dgbot_bringup commissioning.launch.py
fi
ws_mission=false
[[ "$ws_action" != mission ]] || ws_mission=true
# AUTO_ARM is forwarded only after the mock/sim allowlist above. It controls
# logical readiness, not PLC/drive enable; mission intent is separately explicit.
ws_arguments=("backend:=$ws_backend" "gui:=${GUI:-true}" "headless:=${HEADLESS:-false}"
  "launch_rviz:=${RVIZ:-true}" "payload_mass:=${PAYLOAD:-0.0}" "auto_arm:=${AUTO_ARM:-true}"
  'allow_test_source:=false' "run_mission:=$ws_mission")
if [[ "$ws_action" == navigation || "$ws_action" == mission ]]; then
  for ws_pair in 'MAP:map' 'PARAMS_FILE:params_file' 'MISSION_FILE:mission_file'; do
    ws_key="${ws_pair%%:*}"; ws_value="${!ws_key}"
    [[ -z "$ws_value" ]] || ws_arguments+=("${ws_pair#*:}:=$ws_value")
  done
fi
exec ros2 launch dgbot_bringup "$ws_launch.launch.py" "${ws_arguments[@]}"
