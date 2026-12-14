#!/bin/ksh
# ============================================================================
# compare_j1l9_vs_op.sh  –  ENS hybrid experiment j1l9 vs operational ENS
# ============================================================================
# Overlays the precipitation type scores (AROC, reliability, frequency bias)
# of the two systems in the same plots
# for the 2026 cold-season period (10 Feb-30 Apr and 1 Oct-26 Nov 2026).
#
# Both runs must first have been processed with
#     ksh scripts/prectype_verif/run_pipeline.sh  2026_cold 0001 enfo
#     ksh scripts/prectype_verif/run_pipeline.sh  2026_cold j1l9 enfo
#     ksh scripts/prectype_freqbias/run_freqbias.sh 2026_cold 0001 enfo
#     ksh scripts/prectype_freqbias/run_freqbias.sh 2026_cold j1l9 enfo
#
# Scores use only the (forecast date, step) pairs that both systems have
# (--common-cases): j1l9 has 6-hourly steps and some missing dates, op has
# 3-hourly steps, so op is reduced to j1l9's dates and 6-hourly steps.
#
# Usage (from the repository root):
#     ksh scripts/prectype_verif/compare_j1l9_vs_op.sh [RADIUS_KM] [WINDOW_H]
#
# With a tolerance (e.g. 20 2) it compares the runs made with the same
# tolerance (run_pipeline.sh / run_freqbias.sh ... 20 2) and writes to
# verification_results/2026_cold_enfo_j1l9_vs_0001_r20km_t2h/.
# ============================================================================

SEASON=2026_cold
EXP=j1l9
RADIUS_KM=${1:-0}
WINDOW_H=${2:-0}
D=/ec/vol/enscal/VERIF_PrecipType/VERIF_ptype_all/DATA_preVerif
DFB=/ec/vol/enscal/VERIF_PrecipType/VERIF_ptype_all/DATA_freqbias
PERIOD="10 Feb-30 Apr + 1 Oct-26 Nov 2026"

SFX=$(python3 -c "from utils import tolerance_suffix; print(tolerance_suffix(${RADIUS_KM}, ${WINDOW_H}))") || exit 1
OUT=verification_results/${SEASON}_enfo_${EXP}_vs_0001${SFX}
OP=${SEASON}_enfo_0001${SFX}
EX=${SEASON}_enfo_${EXP}${SFX}
[[ -n "${SFX}" ]] && PERIOD="${PERIOD} — tolerance ${RADIUS_KM} km, ±${WINDOW_H} h"

OP_LABEL="IFS-op ENS"
EXP_LABEL="ENS hybrid (${EXP})"

SCRIPT_DIR=$(dirname "$0")
mkdir -p "${OUT}"

# Op first, experiment last: the last series is drawn solid.
python3 "${SCRIPT_DIR}/compare_seasons_aroc.py" --common-cases \
    --series "${D}/${OP}" "${OP_LABEL}" \
    --series "${D}/${EX}" "${EXP_LABEL}" \
    --title "AROC by forecast day — ${OP_LABEL} vs ${EXP_LABEL} — ${PERIOD}" \
    --out "${OUT}/aroc_by_day_${EXP}_vs_op.png" || exit 1

python3 "${SCRIPT_DIR}/compare_seasons_reliability.py" --common-cases \
    --series "${D}/${OP}" "${OP_LABEL}" \
    --series "${D}/${EX}" "${EXP_LABEL}" \
    --title "Reliability — ${OP_LABEL} vs ${EXP_LABEL} — ${PERIOD}" \
    --out "${OUT}/reliability_${EXP}_vs_op.png" || exit 1

python3 "${SCRIPT_DIR}/../prectype_freqbias/compare_freqbias.py" --common-cases \
    --series "${DFB}/${OP}" "${OP_LABEL}" \
    --series "${DFB}/${EX}" "${EXP_LABEL}" \
    --title "Frequency bias — ${OP_LABEL} vs ${EXP_LABEL} — ${PERIOD}" \
    --out-dir "${OUT}/freqbias" || exit 1

echo "Plots in ${OUT}/"
