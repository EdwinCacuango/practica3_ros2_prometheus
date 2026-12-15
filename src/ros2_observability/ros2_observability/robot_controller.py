import json
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from ros2_observability.command_validation import classify_command

class RobotController(Node):
    def __init__(self):
        super().__init__('robot_controller')
        self.declare_parameter('initial_battery', 100.0)
        self.battery = float(self.get_parameter('initial_battery').value)
        self.errors = 0
        self.subscription = self.create_subscription(Twist, '/cmd_vel', self.command_callback, 10)
        self.publisher = self.create_publisher(String, '/robot/status', 10)
        self.timer = self.create_timer(1.0, self.publish_status)

    def command_callback(self, msg):
        reason = classify_command(msg.linear.x, msg.angular.z)
        if reason is not None:
            self.errors += 1
            self.get_logger().warning(f'Invalid command rejected ({reason})')
            return
        self.get_logger().debug('Command accepted')

    def publish_status(self):
        self.battery = max(0.0, self.battery - 0.1)
        msg = String()
        msg.data = json.dumps({'battery': self.battery, 'errors': self.errors})
        self.publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = RobotController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
