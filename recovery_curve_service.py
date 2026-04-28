# recovery_curve_service.py
# ULTRAHAND — Recovery Curve Service
# Generates session-by-session ROM curve until full recovery.

import copy
import logging

from model_service import predict_progression
from config import JOINT_ANGLE_COLUMNS, JOINT_NORMAL_ROM

logger = logging.getLogger(__name__)


def _compute_avg_rom(patient_data):
    values = [float(patient_data[col]) for col in JOINT_ANGLE_COLUMNS if col in patient_data]
    return round(sum(values) / len(values), 2) if values else 0.0


def _count_deficit_joints(patient_data):
    return sum(
        1 for col in JOINT_ANGLE_COLUMNS
        if col in patient_data
        and float(JOINT_NORMAL_ROM.get(col, 90)) - float(patient_data[col]) > 1.0
    )


def _compute_total_deficit(patient_data):
    return sum(
        max(float(JOINT_NORMAL_ROM.get(col, 90)) - float(patient_data[col]), 0)
        for col in JOINT_ANGLE_COLUMNS if col in patient_data
    )


def _is_fully_recovered(patient_data):
    for col in JOINT_ANGLE_COLUMNS:
        if col in patient_data:
            if float(patient_data[col]) < float(JOINT_NORMAL_ROM.get(col, 90)) - 1.0:
                return False
    return True


def generate_recovery_curve(patient_data: dict, max_sessions: int = 200) -> list:
    simulated = copy.deepcopy(patient_data)
    curve     = []

    for session in range(1, max_sessions + 1):

        if _is_fully_recovered(simulated):
            break

        try:
            progress = max(0.1, predict_progression(simulated))
        except Exception as e:
            logger.error(f"[recovery_curve] Prediction failed session {session}: {e}")
            break

        # Same fixed ROM update as simulator_service
        n_deficit   = max(_count_deficit_joints(simulated), 1)
        avg_deficit = max(_compute_total_deficit(simulated) / n_deficit, 0.001)

        for col in JOINT_ANGLE_COLUMNS:
            if col in simulated:
                normal  = float(JOINT_NORMAL_ROM.get(col, 90))
                current = float(simulated[col])
                gap     = normal - current
                if gap > 0:
                    scale          = gap / avg_deficit
                    joint_gain     = progress * scale
                    simulated[col] = round(min(current + joint_gain, normal), 2)

        avg_rom = _compute_avg_rom(simulated)
        point   = {"session": session, "avg_rom": avg_rom}

        for col in JOINT_ANGLE_COLUMNS:
            if col in simulated:
                point[col] = round(float(simulated[col]), 2)

        curve.append(point)

    return curve