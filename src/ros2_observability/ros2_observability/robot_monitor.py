import json
import math
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from prometheus_client import Counter, Gauge, Histogram, start_http_server

# Ejemplo inicial. TODO 1: definir las demás métricas del README.
MESSAGES = Counter('ros2_messages_total', 'ROS 2 messages received', ['topic'])

class RobotMonitor(Node):
    def __init__(self):
        super().__init__('robot_monitor')
        self.previous_errors = None
        self.command_subscription = self.create_subscription(Twist, '/cmd_vel', self.command_callback, 10)
        self.status_subscription = self.create_subscription(String, '/robot/status', self.status_callback, 10)
        MESSAGES.labels(topic='/cmd_vel')
        MESSAGES.labels(topic='/robot/status')
        # TODO 2: inicializar métricas y estado de seguimiento.
        start_http_server(8000, addr='127.0.0.1')
        self.get_logger().info('Exporter listening on localhost:8000')

    def command_callback(self, msg):
        MESSAGES.labels(topic='/cmd_vel').inc()
        # TODO 3: instrumentar velocidad, timestamp, comandos inválidos y duración.

    def status_callback(self, msg):
        MESSAGES.labels(topic='/robot/status').inc()
        # TODO 4: validar JSON, actualizar batería y contabilizar errores.
        # Considerar reinicios del controlador y mensajes malformados.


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
