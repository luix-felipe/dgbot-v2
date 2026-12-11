"""Mede retornos de um alvo fixo em um PCAP existente. Não abre hardware."""

import argparse
from hashlib import file_digest
import json
import math
from pathlib import Path
from statistics import median

from olei_bench_stream import live_turns


def percentile95(values):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * 0.95) - 1]


def describe(pcap, reference_m, bearing_deg, half_width_deg):
    minimum = 18000 + 100 * (bearing_deg - half_width_deg)
    maximum = 18000 + 100 * (bearing_deg + half_width_deg)
    stamps, hits, within_turn_spans = [], [], []
    ray_count = 0
    with pcap.open('rb') as stream:
        sha256 = file_digest(stream, 'sha256').hexdigest()
    with pcap.open('rb') as stream:
        for frame in live_turns(stream.fileno(), capture_clock=True):
            if frame is None:
                continue
            stamp_ns, (angles, ranges) = frame
            stamps.append(stamp_ns)
            sector = [r for a, r in zip(angles, ranges, strict=True) if minimum <= a <= maximum]
            ray_count += len(sector)
            valid = [r for r in sector if r is not None]
            if valid:
                hits.append((median(valid), len(valid)))
                within_turn_spans.append(max(valid) - min(valid))
    intervals = [(b - a) / 1e6 for a, b in zip(stamps, stamps[1:])]
    duration_ms = sum(intervals)
    centers = [center for center, _ in hits]
    median_mm = median(centers) if centers else None
    errors = [abs(center - 1000 * reference_m) for center in centers]
    warnings = []
    if len(stamps) < 30:
        warnings.append('Menos de 30 voltas completas; repita com captura mais longa.')
    if not hits or len(hits) < len(stamps) * 0.95:
        warnings.append('Poucas voltas com retorno no setor; confira o alinhamento com o alvo.')
    if within_turn_spans and percentile95(within_turn_spans) > 100:
        warnings.append('Setor com dispersão acima de 100 mm; pode misturar alvo e fundo.')
    if any(gap <= 0 for gap in intervals):
        warnings.append('Timestamp PCAP não crescente entre voltas; taxa não calculada.')
    return {
        'pcap': pcap.name,
        'sha256': sha256,
        'referencia_m': reference_m,
        'angulo_relativo_centro_deg': bearing_deg,
        'meia_largura_setor_deg': half_width_deg,
        'primeira_volta_host_epoch_ns': stamps[0] if stamps else None,
        'voltas_completas': len(stamps),
        'voltas_com_retorno_no_setor': len(hits),
        'raios_no_setor': ray_count,
        'raios_com_retorno_no_setor': sum(n for _, n in hits),
        'distancia_mediana_mm': median_mm,
        'erro_mediano_assinado_mm': round(median_mm - 1000 * reference_m, 3)
        if median_mm is not None else None,
        'p95_erro_absoluto_por_volta_mm': round(percentile95(errors), 3) if errors else None,
        'p95_amplitude_dos_retornos_por_volta_mm': percentile95(within_turn_spans),
        'taxa_de_voltas_completas_hz': round(len(intervals) * 1000 / duration_ms, 3)
        if intervals and min(intervals) > 0 else None,
        'p95_intervalo_entre_voltas_ms': percentile95(intervals) if intervals and min(intervals) > 0 else None,
        'observacoes': warnings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pcap', type=Path)
    parser.add_argument('distancia_m', type=float, help='Distância de referência em metros.')
    parser.add_argument('--angulo', type=float, default=0, help='Ângulo no gráfico relativo, em graus.')
    parser.add_argument('--meia-largura', type=float, default=2, help='Meia largura do setor, em graus.')
    args = parser.parse_args()
    if not (0.2 <= args.distancia_m <= 25 and 0.5 <= args.meia_largura <= 15
            and abs(args.angulo) + args.meia_largura <= 135):
        parser.error('Use referência de 0,2–25 m, janela de 0,5–15° e setor dentro de ±135°.')
    try:
        report = describe(args.pcap, args.distancia_m, args.angulo, args.meia_largura)
    except (ValueError, OSError) as error:
        parser.exit(1, f'OLEI: {error}\n')
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report['voltas_completas'] else 3


if __name__ == '__main__':
    raise SystemExit(main())
