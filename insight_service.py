# insight_service.py
# ULTRAHAND — Clinical Insight Service
# Shows full day-by-day plan with: mode, speed, reps, duration,
# progress score, per-joint ROM, recovery trend, fatigue/soreness notes

import logging

from model_service import predict_progression
from simulator_service import generate_full_plan
from config import JOINT_ANGLE_COLUMNS, JOINT_NORMAL_ROM

logger = logging.getLogger(__name__)


def _get(data, *keys, default=None):
    for key in keys:
        if key in data:
            return data[key]
    return default


def generate_patient_insight(patient_data: dict) -> str:

    try:
        progress_score = predict_progression(patient_data)
    except Exception as e:
        return f"Error: Could not generate prediction. {e}"

    try:
        plan = generate_full_plan(patient_data)
    except Exception as e:
        return f"Error: Could not generate plan. {e}"

    # Patient fields
    severity     = str(_get(patient_data, "severity_level",    default="Unknown"))
    diagnosis    = _get(patient_data, "Diagnosis",  "diagnosis",  default="Unknown")
    hand_side    = _get(patient_data, "Hand_Side",  "hand_side",  default="Unknown")
    current_mode = _get(patient_data, "Therapy_Mode","therapy_mode",default="Unknown")
    stiffness    = _get(patient_data, "pre_session_stiffness",  default="Not recorded")

    total_days  = plan.get("total_days_to_recovery", "N/A")
    initial_rom = plan.get("initial_avg_rom", 0)
    normal_rom  = plan.get("standard_normal_avg_rom", 0)
    sessions    = plan.get("sessions", [])
    groups      = plan.get("plan_groups", [])

    severity_map = {
        "Mild":     "mild impairment — good prognosis",
        "Moderate": "moderate impairment — steady progress expected",
        "Severe":   "severe impairment — intensive therapy recommended",
    }
    severity_desc = severity_map.get(severity, f"level: {severity}")

    if progress_score > 3:
        speed_note = "Patient is responding well — rapid recovery expected."
    elif progress_score > 1.5:
        speed_note = "Steady progress — maintain consistent attendance."
    else:
        speed_note = "Slow progress — consider reviewing therapy intensity."

    # Joint ROM starting table
    joint_lines = []
    for col in JOINT_ANGLE_COLUMNS:
        if col in patient_data:
            current = float(patient_data.get(col, 0))
            normal  = float(JOINT_NORMAL_ROM.get(col, 90))
            deficit = max(normal - current, 0)
            pct     = round((current / normal) * 100) if normal > 0 else 0
            bar     = "█" * int(pct/10) + "░" * (10 - int(pct/10))
            joint_lines.append(
                f"  {col:<22} {current:>6.1f} / {normal:.0f} deg  "
                f"[{bar}] {pct}%  deficit: {deficit:.1f} deg"
            )
    joint_table = "\n".join(joint_lines) if joint_lines else "  No joint data."

    # Summary plan groups
    group_lines = []
    for g in groups:
        group_lines.append(
            f"  {g['day_range']:<24}  "
            f"{g['therapy_mode']:<26}  "
            f"Speed: {g['speed']:<8}  "
            f"Intensity: {g['intensity']:<10}  "
            f"{g['session_duration_min']} min  "
            f"{g['repetitions']} reps  "
            f"end ROM: {g['avg_rom_at_end']} deg"
        )
    group_table = "\n".join(group_lines) if group_lines else "  No plan generated."

    # Full day-by-day table
    day_lines = []

    # Header
    key_joints = ["index_mcp", "index_pip", "thumb_mcp", "wrist_flexion", "wrist_extension"]
    joint_headers = "  ".join(f"{j:<12}" for j in key_joints)
    day_lines.append(
        f"  {'Day':<5} {'Mode':<26} {'Spd':<7} {'Min':<5} {'Reps':<6} "
        f"{'Prog':>6} {'AvgROM':>7} {'Trend':<12} {'Notes':<30}  "
        f"{joint_headers}"
    )
    day_lines.append("  " + "-" * 170)

    for s in sessions:
        trend_icon = {"increasing": "↑ up", "declining": "↓ down", "stable": "→ stable"}.get(
            s["recovery_trend"], s["recovery_trend"]
        )
        soreness_flag = " [SORE]" if s["soreness_active"] else ""
        joint_vals = "  ".join(
            f"{s['joint_rom'].get(j, '-'):<12}" for j in key_joints
        )
        day_lines.append(
            f"  {s['day']:<5} "
            f"{s['therapy_mode']:<26} "
            f"{s['speed']:<7} "
            f"{s['session_duration_min']:<5} "
            f"{s['repetitions']:<6} "
            f"{s['actual_progress']:>6.2f} "
            f"{s['avg_rom_after']:>7.2f} "
            f"{trend_icon:<12} "
            f"{(s['session_notes'] + soreness_flag):<30}  "
            f"{joint_vals}"
        )

    day_table = "\n".join(day_lines)

    summary = (
        "=" * 80 + "\n"
        "ULTRAHAND — Patient Analysis & Full Recovery Plan\n"
        "=" * 80 + "\n\n"

        "PATIENT PROFILE\n"
        "-" * 50 + "\n"
        f"  Diagnosis             : {diagnosis}\n"
        f"  Affected hand         : {hand_side}\n"
        f"  Severity              : {severity}  ({severity_desc})\n"
        f"  Pre-session stiffness : {stiffness}\n"
        f"  Current therapy mode  : {current_mode}\n\n"

        "JOINT ROM AT DAY 1  (current / standard normal)\n"
        "-" * 80 + "\n"
        f"{joint_table}\n\n"

        "RECOVERY OVERVIEW\n"
        "-" * 50 + "\n"
        f"  Starting avg ROM           : {initial_rom:.1f} deg\n"
        f"  Recovery goal (normal ROM) : {normal_rom:.1f} deg\n"
        f"  Predicted progress/session : {round(progress_score, 2)} deg\n"
        f"  Total days to recovery     : {total_days} days\n"
        f"  {speed_note}\n\n"

        "FATIGUE & SORENESS MODEL\n"
        "-" * 50 + "\n"
        "  Fatigue : builds over sessions in same block, reduces progress up to 25%\n"
        "            resets on therapy mode upgrade\n"
        "  Soreness: spikes every 7 days (muscles overworked), lasts 2 days\n"
        "            reduces duration, reps, and intensity during sore days\n\n"

        "PLAN SUMMARY (grouped by identical settings)\n"
        "-" * 80 + "\n"
        f"{group_table}\n\n"

        "FULL DAY-BY-DAY SESSION PLAN\n"
        "(Prog = ROM gain that day in deg | key joints shown on right)\n"
        "-" * 80 + "\n"
        f"{day_table}\n\n"

        "=" * 80 + "\n"
        "NOTE: AI-generated. Intended to assist — not replace — clinical judgment.\n"
        "=" * 80
    )

    return summary