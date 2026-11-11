#!/usr/bin/env bash
# Standalone Jazzy provisioning: copy this file alone; no Git or project required.
# Sources: ROS Jazzy Ubuntu deb instructions; Gazebo ROS installation;
# https://control.ros.org/jazzy/doc/getting_started/getting_started.html
# No implicit install from build/test, no pip, no hardware or Windows configuration.
set -eo pipefail

installer_os_file=/etc/os-release
installer_ros_setup=/opt/ros/jazzy/setup.bash
installer_rosdep_list=/etc/ros/rosdep/sources.list.d/20-default.list
# Official immutable release; review URL + digest together when updating.
installer_source_version=1.3.0
installer_source_sha=f31d84adf5054c7d60ded0e82c0f776a77ea33af53d08f40b9ad7c94cca55296
installer_source_url="https://github.com/ros-infrastructure/ros-apt-source/releases/download/${installer_source_version}/ros2-apt-source_${installer_source_version}.noble_all.deb"
installer_bootstrap=(ca-certificates curl gnupg locales software-properties-common)
installer_packages=(build-essential cmake git make pkg-config util-linux
  python3-colcon-common-extensions python3-rosdep python3-pytest python3-numpy
  python3-yaml python3-pil python3-venv xvfb xauth libgl1-mesa-dri libegl1 mesa-utils
  ros-dev-tools ros-jazzy-desktop ros-jazzy-ros-gz
  ros-jazzy-ros2-control ros-jazzy-ros2-controllers ros-jazzy-gz-ros2-control
  ros-jazzy-navigation2 ros-jazzy-nav2-bringup ros-jazzy-slam-toolbox
  ros-jazzy-robot-localization ros-jazzy-xacro ros-jazzy-joint-state-publisher-gui)

installer_fail() { printf 'Erro: %s\n' "$*" >&2; exit 2; }
installer_usage() {
  printf '%s\n' \
    'Uso: bash install.sh [--check | --dry-run | --install] [--yes]' \
    '                    [--workspace DIRETORIO] [--log-dir DIRETORIO]' \
    '  --check    Confere plataforma e dependências, sem rede/sudo/escritas (padrão).' \
    '  --dry-run  Mostra o plano, sem rede/sudo/escritas.' \
    '  --install  Instala explicitamente via apt/rosdep; pede confirmação e sudo.' \
    '  --yes      Dispensa a confirmação textual; somente com --install.' \
    '  --workspace  Opcional: raiz de qualquer workspace com src/ e package.xml.' \
    '               Sem esta opção, nenhum projeto é procurado/lido.' \
    '  --log-dir    Logs da instalação (padrão: ./artifacts/ros2-install).' \
    'Suporte: Ubuntu 24.04 (noble), amd64/arm64, nativo ou WSL2.' \
    'Não compila, não inicia ROS/Gazebo e não configura hardware físico.'
}

installer_platform() {
  [[ -r "$installer_os_file" ]] || installer_fail 'Não foi possível identificar o sistema.'
  # Host-owned metadata, never a downloaded shell file.
  local ID='' VERSION_ID='' VERSION_CODENAME='' UBUNTU_CODENAME=''
  source "$installer_os_file"
  [[ "$ID" == ubuntu && "$VERSION_ID" == 24.04 &&
    "${UBUNTU_CODENAME:-$VERSION_CODENAME}" == noble ]] ||
    installer_fail 'Use Ubuntu 24.04/noble nativo ou no WSL2; outros sistemas não são suportados.'
  installer_arch="$(dpkg --print-architecture)"
  [[ "$installer_arch" == amd64 || "$installer_arch" == arm64 ]] ||
    installer_fail "Arquitetura não suportada: $installer_arch (esperado amd64/arm64)."
  local kernel
  kernel="$(uname -r)"
  installer_host=native
  if [[ "${kernel,,}" == *microsoft* || -n "${WSL_DISTRO_NAME:-}${WSL_INTEROP:-}" ]]; then
    [[ "${kernel,,}" == *microsoft-standard* || "${kernel,,}" == *wsl2* ]] ||
      installer_fail 'WSL1 ou kernel WSL não reconhecido. Confirme WSL2 com wsl --list --verbose no Windows.'
    installer_host=wsl2
  fi
  printf 'Plataforma: Ubuntu 24.04 / %s / %s\n' "$installer_arch" "$installer_host"
  if [[ "$installer_host" == wsl2 ]]; then
    printf 'WSL: use o filesystem Linux, preferencialmente fora de /mnt/c e /mnt/d.\n'
    [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] ||
      printf 'Aviso: sessão gráfica não indicada; WSLg é necessário para janelas, não para build.\n'
  fi
  [[ -z "${VIRTUAL_ENV:-}${CONDA_PREFIX:-}${PYTHONHOME:-}" ]] ||
    installer_fail 'Desative venv/Conda/PYTHONHOME e execute com o Python do sistema.'
  [[ -z "${ROS_DISTRO:-}" || "$ROS_DISTRO" == jazzy ]] ||
    installer_fail 'Outra distribuição ROS está carregada; abra um terminal limpo para Jazzy.'
  if [[ -n "$installer_workspace" ]]; then
    [[ -d "$installer_workspace/src" ]] || installer_fail 'O workspace informado precisa conter src/.'
    installer_workspace="$(cd -- "$installer_workspace" && pwd -P)"
    [[ -n "$(find -H "$installer_workspace/src" -type f -name package.xml -print -quit)" ]] ||
      installer_fail 'Nenhum package.xml encontrado no src/ do workspace informado.'
  fi
}

installer_has_package() {
  [[ "$(dpkg-query -W -f='${Status}' "$1" 2>/dev/null)" == 'install ok installed' ]]
}

installer_plan() {
  printf '%s\n' \
    'Plano: atualizar índices apt; habilitar Ubuntu Universe; instalar ferramentas.' \
    "Configurar repositório ROS com ros2-apt-source $installer_source_version se ausente (SHA-256 fixado)." \
    'Reutilizar pacote ros2-apt-source já instalado; não sobrescrever fontes ROS legadas.' \
    'Instalar ROS 2 Jazzy Desktop e Gazebo Harmonic via ros-jazzy-ros-gz (vendor oficial).' \
    'Instalar RViz, ros2_control/controllers, Nav2, SLAM Toolbox e robot_localization.' \
    'Inicializar rosdep se necessário; atualizar cache Jazzy como usuário.'
  if [[ -n "$installer_workspace" ]]; then
    printf 'Workspace opcional: %s (resolver package.xml de src/ via rosdep).\n' "$installer_workspace"
  else
    printf 'Modo independente: não procura nem exige src/, package.xml, Git ou DGBOT.\n'
  fi
  printf 'Logs/versões da instalação: %s/run.XXXXXX/\n' "$installer_log_dir"
  printf 'Pacotes explícitos: %s\n' "${installer_bootstrap[*]} ${installer_packages[*]}"
  printf 'Bootstrap: %s\nSHA-256: %s\n' "$installer_source_url" "$installer_source_sha"
  printf '%s\n' \
    'Dependências de projeto só são resolvidas com --workspace explícito.' \
    'Não executa upgrade geral, limpeza, build, testes, launch, nós ou serviços ROS.' \
    'Não altera .bashrc, locale global, domínio DDS, GPU, USB, CAN, rede, firmware ou Windows.'
}

installer_underlay() {
  # Only this child shell is changed. Never inherit a compiled workspace overlay.
  unset AMENT_PREFIX_PATH COLCON_PREFIX_PATH CMAKE_PREFIX_PATH PYTHONPATH PYTHONHOME ROS_PACKAGE_PATH
  export PYTHONNOUSERSITE=1 PIP_REQUIRE_VIRTUALENV=true
  source "$installer_ros_setup"
  [[ "${ROS_DISTRO:-}" == jazzy ]] || installer_fail 'Underlay incompatível com Jazzy.'
}

installer_check() {
  local missing=0 package tool
  export PYTHONNOUSERSITE=1
  unset PYTHONPATH
  for package in "${installer_bootstrap[@]}" "${installer_packages[@]}"; do
    if ! installer_has_package "$package"; then
      printf 'Ausente: %s\n' "$package"
      missing=1
    fi
  done
  if [[ ! -f "$installer_ros_setup" ]]; then
    printf 'Ausente: %s\n' "$installer_ros_setup"
    missing=1
  else
    installer_underlay
    for tool in make git cmake colcon rosdep ros2 xacro gz flock; do
      if ! command -v "$tool" >/dev/null; then
        printf 'Ferramenta ausente no underlay: %s\n' "$tool"
        missing=1
      fi
    done
  fi
  if ! /usr/bin/python3 -c 'import sys, numpy, pytest, yaml, PIL
assert sys.version_info[:2] == (3, 12), "Python 3.12 necessário"
assert (1, 26, 4) <= tuple(map(int, numpy.__version__.split(".")[:3])) < (2, 0, 0)
assert (7, 4, 4) <= tuple(map(int, pytest.__version__.split(".")[:3])) < (9, 0, 0)
assert (6, 0, 1) <= tuple(map(int, yaml.__version__.split(".")[:3])) < (7, 0, 0)
print("Python:", sys.version.split()[0], "NumPy:", numpy.__version__, "pytest:", pytest.__version__, "PyYAML:", yaml.__version__)'; then
    printf 'Dependências Python do sistema ausentes ou incompatíveis.\n'
    missing=1
  fi
  # check never refreshes the user's cache and never downloads rosdep sources.
  if [[ -z "$installer_workspace" ]]; then
    printf 'Sem --workspace: conferência do ambiente geral, sem rosdep check de projeto.\n'
  elif command -v rosdep >/dev/null && [[ -f "$installer_ros_setup" ]]; then
    if ! rosdep check --from-paths "$installer_workspace/src" --ignore-src --rosdistro jazzy; then
      printf 'rosdep: há dependências ou cache pendentes; use --install para preparar.\n'
      missing=1
    fi
  else
    printf 'rosdep check indisponível sem underlay e ferramenta.\n'
    missing=1
  fi
  [[ "$missing" == 0 ]] || return 1
  printf 'Ambiente de desenvolvimento conferido; simulação, DDS e hardware NÃO foram validados.\n'
}

installer_legacy_sources() {
  local source_file
  # No migration/deletion of existing unmanaged apt configuration.
  for source_file in /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; do
    [[ -f "$source_file" ]] || continue
    if grep -Eq '^[[:space:]]*[^#[:space:]].*packages\.ros\.org/ros2' "$source_file"; then
      printf 'Fonte ROS sem pacote ros2-apt-source: %s\n' "$source_file" >&2
      return 0
    fi
  done
  return 1
}

installer_finish() {
  local status=$?
  trap - EXIT
  printf 'Instalador encerrado: exit_code=%s\n' "$status"
  printf '%s\n' "$status" > "$installer_run/exit-code.txt"
  if [[ "$status" != 0 ]]; then
    printf 'Instalação não concluída. Pacotes já instalados permanecem; sem rollback automático.\n' >&2
  fi
  exit "$status"
}

installer_install() {
  [[ "$(id -u)" != 0 ]] || installer_fail 'Execute como usuário comum, sem sudo bash; sudo será pedido apenas nas etapas apt/rosdep init.'
  command -v sudo >/dev/null || installer_fail 'sudo ausente; peça ao administrador para preparar o usuário.'
  command -v flock >/dev/null || installer_fail 'flock ausente; instale util-linux antes de prosseguir.'
  if ! installer_has_package ros2-apt-source && installer_legacy_sources; then
    installer_fail 'Revise/migre a fonte ROS legada manualmente; nada foi sobrescrito.'
  fi
  installer_plan
  if [[ "$installer_yes" != true ]]; then
    local answer
    printf '\nIsto altera pacotes e repositórios do sistema. Digite INSTALAR para confirmar: '
    read -r answer || installer_fail 'Sem confirmação; use --install --yes somente após revisar o plano.'
    [[ "$answer" == INSTALAR ]] || installer_fail 'Instalação cancelada.'
  fi
  if [[ -n "$installer_workspace" ]]; then
    # Cooperate with the optional workspace's local build/test, not its drivers.
    mkdir -p "$installer_workspace/artifacts"
    exec 9<>"$installer_workspace/artifacts/.workspace.lock"
    flock -n 9 || installer_fail 'Build/test/instalador já em execução neste workspace.'
  fi
  mkdir -p "$installer_log_dir"
  exec 8<>"$installer_log_dir/.install.lock"
  flock -n 8 || installer_fail 'Outro instalador está usando este diretório de logs.'
  installer_run="$(mktemp -d "$installer_log_dir/run.XXXXXX")"
  exec > >(tee "$installer_run/install.log") 2>&1
  trap installer_finish EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  printf 'Evidência local: %s\n' "$installer_run"
  printf 'ubuntu=24.04\narchitecture=%s\nhost=%s\nros=jazzy\ngazebo=harmonic\nbootstrap_version=%s\nbootstrap_sha256=%s\n' \
    "$installer_arch" "$installer_host" "$installer_source_version" "$installer_source_sha" > "$installer_run/platform.txt"
  printf 'workspace=%s\n' "${installer_workspace:-none}" >> "$installer_run/platform.txt"
  sudo -v
  # UTF-8 for this process only; do not change the user's locale preferences.
  export LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONNOUSERSITE=1
  sudo apt-get -o DPkg::Lock::Timeout=60 update
  sudo apt-get -o DPkg::Lock::Timeout=60 install --no-remove --no-install-recommends -y "${installer_bootstrap[@]}"
  sudo add-apt-repository --yes --no-update universe
  if ! installer_has_package ros2-apt-source; then
    curl --fail --show-error --location --proto '=https' --proto-redir '=https' \
      --tlsv1.2 --retry 2 --connect-timeout 15 --max-time 120 \
      --output "$installer_run/ros2-apt-source.deb" "$installer_source_url"
    printf '%s  %s\n' "$installer_source_sha" "$installer_run/ros2-apt-source.deb" |
      sha256sum --check --status || installer_fail 'SHA-256 do bootstrap inválido; pacote não executado.'
    sudo dpkg -i "$installer_run/ros2-apt-source.deb"
  fi
  sudo apt-get -o DPkg::Lock::Timeout=60 update
  sudo apt-get -o DPkg::Lock::Timeout=60 install --no-remove --no-install-recommends -y "${installer_packages[@]}"
  [[ -f "$installer_ros_setup" ]] || installer_fail 'Instalação apt não forneceu o underlay Jazzy.'
  installer_underlay
  if [[ ! -e "$installer_rosdep_list" && ! -L "$installer_rosdep_list" ]]; then
    sudo rosdep init
  fi
  rosdep update --rosdistro jazzy
  if [[ -n "$installer_workspace" ]]; then
    # Refuse pip fallback: no sudo for pip, and pip requires an active venv.
    rosdep install --from-paths "$installer_workspace/src" --ignore-src --rosdistro jazzy --as-root pip:false -y
  fi
  installer_check
  dpkg-query -W -f='${binary:Package}\t${Version}\n' > "$installer_run/packages.tsv"
  printf '\nPreparação concluída. Para comandos ROS em outro terminal:\n  source /opt/ros/jazzy/setup.bash\n'
  printf 'Dependências específicas de novos projetos: repita com --workspace /caminho/do/workspace.\n'
  printf 'Nenhum build, teste de runtime ou acesso ao robô foi executado.\n'
}

installer_main() {
  local mode=--check selected=false
  installer_yes=false
  installer_workspace=''
  installer_log_dir=''
  while (($#)); do
    case "$1" in
      --check|--dry-run|--install)
        [[ "$selected" == false ]] || installer_fail 'Escolha apenas um modo.'
        mode="$1"; selected=true ;;
      --yes) installer_yes=true ;;
      --workspace|--log-dir)
        [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || installer_fail "Informe um diretório após $1."
        if [[ "$1" == --workspace ]]; then
          [[ -z "$installer_workspace" ]] || installer_fail '--workspace repetido.'
          installer_workspace="$2"
        else
          [[ -z "$installer_log_dir" ]] || installer_fail '--log-dir repetido.'
          installer_log_dir="$2"
        fi
        shift ;;
      --help|-h) installer_usage; return 0 ;;
      *) installer_fail "Opção desconhecida: $1" ;;
    esac
    shift
  done
  [[ "$installer_yes" == false || "$mode" == --install ]] || installer_fail '--yes exige --install.'
  installer_log_dir="${installer_log_dir:-$(pwd -P)/artifacts/ros2-install}"
  [[ "$installer_log_dir" == /* ]] || installer_log_dir="$(pwd -P)/$installer_log_dir"
  installer_platform
  case "$mode" in
    --check) installer_check ;;
    --dry-run) installer_plan ;;
    --install) installer_install ;;
  esac
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  installer_main "$@"
fi
