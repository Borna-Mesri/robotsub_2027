# Base image comes from config/<vehicle>/base_image (see scripts/build_image.sh).
# Pinned by digest so rebuilds are reproducible. Graey: JetPack 6 (L4T R36).
ARG BASE_IMAGE=ultralytics/ultralytics:8.4.104-jetson-jetpack6@sha256:cf694c3e5f96f2339b7607b59469c4ecef1ee6dbd949a9fe90d1b477d8f33a4b
FROM ${BASE_IMAGE}
ENV DEBIAN_FRONTEND=noninteractive
ENV ROS_DISTRO=humble

RUN apt-get update && apt-get install -y \
      curl gnupg lsb-release software-properties-common locales \
      usbutils iproute2 net-tools nano v4l-utils udev \
    && locale-gen en_US en_US.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
      -o /usr/share/keyrings/ros-archive-keyring.gpg \
 && echo "deb [arch=arm64 signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu jammy main" \
      > /etc/apt/sources.list.d/ros2.list \
 && apt-get update && apt-get install -y \
      ros-humble-ros-base ros-humble-cv-bridge ros-humble-vision-opencv \
      ros-humble-image-transport ros-humble-rosbag2 ros-humble-rosbag2-storage-default-plugins \
      ros-humble-foxglove-bridge \
      python3-colcon-common-extensions python3-rosdep \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --no-cache-dir \
      depthai==2.32.0.0 pymavlink==2.4.49 MAVProxy==1.8.74 pyserial future pyyaml pytest

RUN echo "source /opt/ros/humble/setup.bash" >> /root/.bashrc \
 && echo "[ -f /root/robosub_ws/install/setup.bash ] && source /root/robosub_ws/install/setup.bash" >> /root/.bashrc

WORKDIR /root/robosub_ws
CMD ["bash"]
