"""Build and install the amr_vda5050 ROS 2 package (ament_python, the standard for Python packages in ROS 2)."""

from setuptools import find_packages, setup


def package_setup() -> None:
    """Declare the package, its entry point and the marker file ament needs to find it."""
    setup(
        name="amr_vda5050",
        version="0.1.0",
        packages=find_packages(exclude=["test"]),
        data_files=[
            ("share/ament_index/resource_index/packages", ["resource/amr_vda5050"]),
            ("share/amr_vda5050", ["package.xml"]),
        ],
        install_requires=["setuptools", "paho-mqtt==2.2.0", "PyYAML"],
        zip_safe=True,
        maintainer="Karthik",
        maintainer_email="karthik@example.invalid",
        description="VDA 5050 3.0.0 order and state bridge over MQTT for the POC2 AMR.",
        license="Proprietary",
        tests_require=["pytest"],
        entry_points={"console_scripts": ["vda_bridge = amr_vda5050.ros_node:main"]},
    )


package_setup()
