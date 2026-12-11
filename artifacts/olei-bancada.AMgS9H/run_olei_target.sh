#!/usr/bin/env bash
set -eo pipefail

usage() {
  echo 'Uso: bash run_olei_target.sh DISTANCIA_M [ANGULO_GRAUS] [MEIA_LARGURA_GRAUS]'
  echo 'Exemplo: bash run_olei_target.sh 1.00 0 2 (12 s de captura passiva)'
}

if [[ "${1:-}" == '-h' || "${1:-}" == '--help' ]]; then
  usage
  exit 0
fi
if (( $# < 1 || $# > 3 )); then
  usage >&2
  exit 2
fi
bench_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
artifact_dir="$(dirname -- "$bench_dir")"
if [[ ! -r "$bench_dir/olei_bench_decoder.so" ]]; then
  echo 'OLEI: biblioteca de bancada ausente; captura não iniciada.' >&2
  exit 1
fi

distance="$1"
bearing="${2:-0}"
window="${3:-2}"
if ! /usr/bin/python3 - "$distance" "$bearing" "$window" <<'PY'
import sys
try:
    reference, bearing, half_width = map(float, sys.argv[1:])
except ValueError:
    sys.exit(1)
if not (0.2 <= reference <= 25 and 0.5 <= half_width <= 15
        and abs(bearing) + half_width <= 135):
    sys.exit(1)
PY
then
  echo 'OLEI: confira distância de referência e setor angular; use ponto decimal.' >&2
  exit 2
fi

sudo -v
result_dir="$(mktemp -d -- "$artifact_dir/olei-medicao.XXXXXX")"
printf 'Capturando por 12 s; mantenha o alvo parado.\nArtefatos: %s\n' "$result_dir"
capture_status=0
timeout --signal=INT --kill-after=2s 12s sudo -n tcpdump \
  --immediate-mode -i enp87s0 -p -nn -s 0 -U -w - \
  'udp and src host 192.168.1.100 and dst host 192.168.1.10 and dst port 2368' \
  > "$result_dir/olei.pcap" 2> "$result_dir/tcpdump.log" || capture_status=$?
if (( capture_status != 0 && capture_status != 124 )); then
  printf 'Falha na captura (%s); veja %s/tcpdump.log.\n' "$capture_status" "$result_dir" >&2
  exit "$capture_status"
fi
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 "$bench_dir/report_olei_target.py" \
  "$result_dir/olei.pcap" "$distance" --angulo="$bearing" --meia-largura="$window" |
  tee "$result_dir/resultado.json"
