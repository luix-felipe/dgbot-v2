#!/usr/bin/env bash
# Local/CI entry point. All runtime gates use mock, Gazebo or TCP loopback.
set -eo pipefail

ci_repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ci_dir="${DGBOT_CI_DIR:-${ci_repo}/artifacts/ci}"
ci_mode="${1:-static}"
case "$ci_mode" in
  build|static|mock|motion-sim|simulation) ;;
  *) printf 'Usage: bash scripts/ci.sh {build|static|mock|motion-sim|simulation}\n' >&2; exit 2 ;;
esac
mkdir -p "$ci_dir/results"
ci_dir="$(cd -- "$ci_dir" && pwd)"
# CTest writes shared per-target XML, including transient missing-result files.
# A second gate in this build tree could collect those as its own evidence.
exec 9>"$ci_dir/.run.lock"
if ! flock -n 9; then
  printf 'CI directory already in use; run gates sequentially or use another DGBOT_CI_DIR.\n' >&2
  exit 2
fi
cd -- "$ci_repo"
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID="${DGBOT_CI_DOMAIN_ID:-166}"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
unset ROS_LOCALHOST_ONLY
export ROS_LOG_DIR="$ci_dir/results/ros"
export GZ_PARTITION="dgbot_ci_${ci_mode}_$$"
export LIBGL_ALWAYS_SOFTWARE=1
export CMAKE_BUILD_PARALLEL_LEVEL="${DGBOT_CI_WORKERS:-2}"

if [[ "$ci_mode" == build ]]; then
  git rev-parse HEAD > "$ci_dir/revision.txt"
  git diff --stat > "$ci_dir/working-tree.txt"
  git status --short >> "$ci_dir/working-tree.txt"
  git ls-files -z --cached --others --exclude-standard | xargs -0 -r sha256sum > "$ci_dir/sources.sha256"
  dpkg-query -W -f='${Package}\t${Version}\n' > "$ci_dir/packages.tsv"
  colcon --log-base "$ci_dir/log" build --base-paths "$ci_repo/src" \
    --build-base "$ci_dir/build" --install-base "$ci_dir/install" \
    --symlink-install --parallel-workers "${DGBOT_CI_WORKERS:-2}" \
    --event-handlers console_direct+ --cmake-args \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo -DBUILD_TESTING=ON \
    -DDGBOT_ENABLE_MECANUM_TESTS=ON -DDGBOT_ENABLE_SAFETY_TESTS=ON \
    -DDGBOT_ENABLE_SAFETY_MOTION_TESTS=ON -DDGBOT_ENABLE_INDUSTRIAL_TESTS=ON \
    -DDGBOT_ENABLE_BRINGUP_TESTS=ON -DDGBOT_ENABLE_TRACTION_TESTS=ON -DDGBOT_ENABLE_SENSOR_TESTS=ON -DDGBOT_ENABLE_SIM_TESTS=ON \
    -DDGBOT_ENABLE_MAPPING_TESTS=ON -DDGBOT_ENABLE_NAVIGATION_TESTS=ON \
    2>&1 | tee "$ci_dir/results/build.log"
  exit 0
fi

if [[ ! -f "$ci_dir/install/setup.bash" ]]; then
  printf 'Missing CI overlay. Run bash scripts/ci.sh build first.\n' >&2
  exit 2
fi
source "$ci_dir/install/setup.bash"
export DGBOT_VALIDATION_DIR
DGBOT_VALIDATION_DIR="$(mktemp -d "$ci_dir/results/${ci_mode}.XXXXXX")"
touch "$DGBOT_VALIDATION_DIR/started"

ci_test_status=0
if [[ "$ci_mode" == static ]]; then
  # Exercise the command interface with fake tools, without launching ROS.
  python3 -m pytest scripts/test_ws.py -q \
    --junitxml="$DGBOT_VALIDATION_DIR/tools.xunit.xml" \
    2>&1 | tee "$DGBOT_VALIDATION_DIR/tools.log" || ci_test_status=$?
fi
if [[ "$ci_mode" == motion-sim ]]; then
  timeout --signal=INT --kill-after=15s 150s ros2 launch dgbot_hardware \
    validate_motion.launch.py backend:=sim gui:=false headless:=true \
    include_diagonals:=true include_combined:=true \
    2>&1 | tee "$DGBOT_VALIDATION_DIR/combined-motion.log"
  exit 0
fi

case "$ci_mode" in
  static) ci_filter=(-E runtime) ;;
  mock) ci_filter=(-R '^test_(mecanum|industrial|traction|traction_chain|dgbot_system|safety|safety_motion|sensors)_runtime$') ;;
  simulation) ci_filter=(-R '^test_(localization|mapping|navigation|bringup)_runtime$') ;;
esac
colcon --log-base "$ci_dir/log" test --build-base "$ci_dir/build" \
  --install-base "$ci_dir/install" --executor sequential \
  --event-handlers console_direct+ --return-code-on-test-failure \
  --ctest-args --output-on-failure -j1 "${ci_filter[@]}" \
  2>&1 | tee "$DGBOT_VALIDATION_DIR/colcon.log" || ci_test_status=$?
mkdir -p "$DGBOT_VALIDATION_DIR/xml"
# Report only this invocation's fresh JUnit/GTest output, not old failures or
# CTest wrapper counts left in the same build tree by a different gate.
(
  cd -- "$ci_dir/build"
  find . -type f -path './*/test_results/*' -name '*.xml' \
    -newer "$DGBOT_VALIDATION_DIR/started" \
    -exec cp --parents --target-directory="$DGBOT_VALIDATION_DIR/xml" -- {} +
)
if [[ -z "$(find "$DGBOT_VALIDATION_DIR/xml" -type f -name '*.xml' -print -quit)" ]]; then
  printf 'No fresh test XML generated; refusing an empty green gate.\n' >&2
  ci_test_status=1
fi
if [[ -f "$DGBOT_VALIDATION_DIR/tools.xunit.xml" ]]; then
  cp "$DGBOT_VALIDATION_DIR/tools.xunit.xml" "$DGBOT_VALIDATION_DIR/xml/"
fi
colcon test-result --test-result-base "$DGBOT_VALIDATION_DIR/xml" --verbose \
  2>&1 | tee "$DGBOT_VALIDATION_DIR/test-results.log" || ci_test_status=$?

if [[ "$ci_mode" == mock ]]; then
  # Run only the five non-Gazebo bringup cases in the fast job.
  DGBOT_VALIDATION_DIR="$DGBOT_VALIDATION_DIR/bringup" \
    python3 -m pytest src/system/bringup/validation/test_bringup_runtime.py \
    -q -k 'mock or duplicate or startup' \
    --junitxml="$DGBOT_VALIDATION_DIR/bringup.xml" \
    2>&1 | tee "$DGBOT_VALIDATION_DIR/bringup.log" || ci_test_status=$?
fi
exit "$ci_test_status"
