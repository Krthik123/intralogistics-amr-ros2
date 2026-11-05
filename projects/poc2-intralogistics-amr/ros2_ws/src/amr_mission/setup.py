from setuptools import find_packages, setup

PACKAGE_NAME = "amr_mission"

setup(
    name=PACKAGE_NAME,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + PACKAGE_NAME]),
        ("share/" + PACKAGE_NAME, ["package.xml"]),
        ("share/" + PACKAGE_NAME + "/config", ["config/mission.yaml"]),
    ],
    install_requires=["setuptools", "pyyaml"],
    zip_safe=True,
    maintainer="Karthik",
    maintainer_email="karthikvankadaru1@gmail.com",
    description="POC2 mission node: pick-up, drop-off and dock through Nav2, with retries.",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "mission = amr_mission.mission:main",
        ],
    },
)
