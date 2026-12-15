from setuptools import setup
package_name = 'ros2_observability'
setup(name=package_name, version='0.0.1', packages=[package_name],
      data_files=[('share/ament_index/resource_index/packages', ['resource/' + package_name]), ('share/' + package_name, ['package.xml'])],
      install_requires=['setuptools'], zip_safe=True,
      maintainer='Student', maintainer_email='student@example.org',
      description='ROS 2 observability lab', license='Apache-2.0',
      entry_points={'console_scripts': [
          'command_publisher = ros2_observability.command_publisher:main',
          'robot_controller = ros2_observability.robot_controller:main',
          'robot_monitor = ros2_observability.robot_monitor:main']})
