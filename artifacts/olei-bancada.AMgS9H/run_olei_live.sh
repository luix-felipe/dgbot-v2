#!/usr/bin/env bash
set -eo pipefail

bench_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
viewer_args=(--fluxo-pcap)
open_rviz=true

usage() { echo 'Uso: bash run_olei_live.sh [--scan] [--so-terminal]'; }
for arg in "$@"; do
  case "$arg" in
    -h|--help) usage; exit 0 ;;
    --scan) viewer_args+=(--scan) ;;
    --so-terminal) viewer_args+=(--so-terminal); open_rviz=false ;;
    *) usage >&2; exit 2 ;;
  esac
done
if [[ ! -r "$bench_dir/olei_bench_decoder.so" ]]; then
  echo 'OLEI: biblioteca de bancada não encontrada. A captura não foi iniciada.' >&2
  exit 1
fi
if [[ "$open_rviz" == true ]]; then
  source /opt/ros/jazzy/setup.bash
fi

# Apenas captura passiva, filtrada pela origem e pelo destino de bancada.
sudo -v
sudo -n tcpdump --immediate-mode -i enp87s0 -p -nn -s 0 -U -w - \
  'udp and src host 192.168.1.100 and dst host 192.168.1.10 and dst port 2368' |
  PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 "$bench_dir/replay_olei_rviz.py" "${viewer_args[@]}"
