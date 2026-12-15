"""Límites y validación de comandos /cmd_vel.

Fuente única de verdad compartida por robot_controller y robot_monitor,
y probada de forma aislada en la prueba de regresión (Tarea F).
"""
import math

MAX_LINEAR_MPS = 1.0
MAX_ANGULAR_RADPS = 2.0


def classify_command(linear, angular):
    """Devuelve None si el comando es válido; si no, el motivo del rechazo.

    El orden replica el del controlador: no finito → lineal → angular.
    Cada comando inválido devuelve un único motivo.
    """
    if not math.isfinite(linear) or not math.isfinite(angular):
        return 'non_finite'
    if abs(linear) > MAX_LINEAR_MPS:
        return 'linear_out_of_range'
    if abs(angular) > MAX_ANGULAR_RADPS:
        return 'angular_out_of_range'
    return None