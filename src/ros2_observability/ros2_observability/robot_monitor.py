import json
import math
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from prometheus_client import Counter, Gauge, Histogram, start_http_server, REGISTRY
from ros2_observability.command_validation import classify_command


# Buckets del histograma (segundos), ajustados con datos reales (4e-3):
# 7685 observaciones a 10 Hz → 90,5 % ≤ 50 µs, media ≈ 39 µs, p95 en 50–100 µs.
# Se añaden 10 y 25 µs (resolución donde está la mayoría) y 75 µs (el p95 del
# dashboard cae en 50–100 µs). Los buckets altos captan picos (GC, carga E4).
CALLBACK_BUCKETS = (0.00001, 0.000025, 0.00005, 0.000075, 0.0001, 0.00025,
                    0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05)

# Motivos de comando inválido: conjunto cerrado → cardinalidad acotada (3 series).
INVALID_REASONS = ("non_finite", "linear_out_of_range", "angular_out_of_range")

# Counters
MESSAGES = Counter("ros2_messages_total", "ROS 2 messages received", ["topic"])
INVALID_COMMANDS = Counter(
    "ros2_invalid_commands_total",
    "Invalid /cmd_vel commands observed by the monitor",
    ["reason"],
)
ROBOT_ERRORS = Counter(
    "ros2_robot_errors_total", "Controller error increments observed in /robot/status"
)

# Gauges que NO se publican hasta tener un dato válido (registry=None):
# así "sin datos" (serie ausente) no se confunde con "valor 0".
LINEAR_VELOCITY = Gauge(
    "ros2_linear_velocity_mps", "Last requested linear velocity (m/s)", registry=None
)
ANGULAR_VELOCITY = Gauge(
    "ros2_angular_velocity_radps",
    "Last requested angular velocity (rad/s)",
    registry=None,
)
BATTERY = Gauge(
    "ros2_robot_battery_percent",
    "Simulated battery level from last valid status (%)",
    registry=None,
)

# Gauge de timestamp: se inicializa en TODO 2.
LAST_COMMAND_TIMESTAMP = Gauge(
    "ros2_last_message_timestamp_seconds",
    "Unix time of the last /cmd_vel command received",
)

# Histogram
CALLBACK_DURATION = Histogram(
    "ros2_callback_duration_seconds",
    "Processing time of the /cmd_vel callback (not end-to-end latency)",
    buckets=CALLBACK_BUCKETS,
)


def parse_status(data):
    """Valida el JSON de /robot/status. Devuelve (battery, errors) o lanza ValueError.

    Entrada no confiable: cualquier nodo del dominio puede publicar en el topic.
    El mensaje se acepta completo o se rechaza (no se usan campos sueltos).
    """
    status = json.loads(data)  # JSONDecodeError es subclase de ValueError
    if not isinstance(status, dict):
        raise ValueError("status is not a JSON object")
    battery = status.get("battery")
    errors = status.get("errors")
    # bool es subclase de int en Python: se excluye explícitamente.
    if isinstance(battery, bool) or not isinstance(battery, (int, float)):
        raise ValueError("battery missing or not numeric")
    # json acepta NaN/Infinity: se rechazan, igual que valores imposibles.
    if not math.isfinite(battery) or not 0.0 <= battery <= 100.0:
        raise ValueError("battery not finite or out of range")
    if isinstance(errors, bool) or not isinstance(errors, int) or errors < 0:
        raise ValueError("errors missing or not a non-negative integer")
    return float(battery), errors


class RobotMonitor(Node):
    def __init__(self):
        super().__init__("robot_monitor")
        self.previous_errors = None
        self.command_subscription = self.create_subscription(
            Twist, "/cmd_vel", self.command_callback, 10
        )
        self.status_subscription = self.create_subscription(
            String, "/robot/status", self.status_callback, 10
        )
        MESSAGES.labels(topic="/cmd_vel")
        MESSAGES.labels(topic="/robot/status")

        # TODO 2: inicializar métricas y estado de seguimiento.
        # Counters con etiquetas: crear las series a 0 para que increase()
        # detecte el primer incremento (si la serie naciera en 1, no se vería).
        for reason in INVALID_REASONS:
            INVALID_COMMANDS.labels(reason=reason)
        # Timestamp: se inicializa con el arranque del monitor. Significado:
        # "último comando, o arranque del monitor si aún no hubo ninguno".
        # Evita un time()-0 enorme al inicio y permite detectar un publicador
        # que nunca llega a arrancar.
        LAST_COMMAND_TIMESTAMP.set(time.time())
        # Gauges diferidos (velocidades, batería) ya publicados en /metrics.
        self._published_gauges = set()

        start_http_server(8000, addr="127.0.0.1")
        self.get_logger().info("Exporter listening on localhost:8000")

    def _publish_gauge(self, gauge):
        """Publica en /metrics un Gauge diferido la primera vez que tiene dato válido."""
        if gauge not in self._published_gauges:
            REGISTRY.register(gauge)
            self._published_gauges.add(gauge)

    def command_callback(self, msg):
        # Duración del procesamiento del callback (perf_counter, monótono).
        # No es latencia extremo a extremo: no incluye transporte DDS ni cola.
        with CALLBACK_DURATION.time():
            MESSAGES.labels(topic="/cmd_vel").inc()
            # Cualquier comando recibido (válido o no) prueba comunicación viva.
            LAST_COMMAND_TIMESTAMP.set(time.time())

            linear, angular = msg.linear.x, msg.angular.z

            reason = classify_command(linear, angular)
            if reason is not None:
                INVALID_COMMANDS.labels(reason=reason).inc()

            # Velocidades: solo valores finitos (también fuera de rango, porque
            # es lo solicitado). Ante inf/NaN se conserva el último valor finito.
            if math.isfinite(linear):
                LINEAR_VELOCITY.set(linear)
                self._publish_gauge(LINEAR_VELOCITY)
            if math.isfinite(angular):
                ANGULAR_VELOCITY.set(angular)
                self._publish_gauge(ANGULAR_VELOCITY)

    def status_callback(self, msg):
        MESSAGES.labels(topic="/robot/status").inc()
        try:
            battery, errors = parse_status(msg.data)
        except (ValueError, RecursionError) as exc:
            # RecursionError: JSON anidado en exceso; sin capturarlo, tumba el nodo.
            # No se registra el contenido recibido (no confiable), solo el motivo.
            self.get_logger().warning(
                f"Malformed /robot/status ignored: {exc}", throttle_duration_sec=5.0
            )
            return

        # Batería: se publica con el primer estado válido (antes, serie ausente).
        BATTERY.set(battery)
        self._publish_gauge(BATTERY)

        # Errores: el controlador envía un acumulado; el Counter necesita incrementos.
        if self.previous_errors is None:
            # Primera muestra: línea base, sin incrementar (ver documentación).
            pass
        elif errors >= self.previous_errors:
            ROBOT_ERRORS.inc(errors - self.previous_errors)
        else:
            # Acumulado menor que el anterior: el controlador se reinició.
            # Los errores actuales son los ocurridos desde el reinicio.
            self.get_logger().info(
                "Controller restart detected (error count decreased)"
            )
            ROBOT_ERRORS.inc(errors)
        self.previous_errors = errors


def main(args=None):
    rclpy.init(args=args)
    node = RobotMonitor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
