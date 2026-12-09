# Bunseki in a container, for a Linux server without a graphics card: the viewer drawing in software on a virtual
# display, Bunseki's daemon, and `bunseki mcp` over WebSocket for an MCP host on the same machine. docs/linux.md.
#
# Build from the repository's top folder, with the Linux viewer's tarball at docker/viewer.tar.xz:
#   docker build -f docker/Dockerfile -t bunseki .
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
      tini ca-certificates xz-utils procps python3 python3-venv \
      xvfb xauth libgl1 libglx-mesa0 libgl1-mesa-dri libegl1 libegl-mesa0 libglu1-mesa libgbm1 \
      libgtk-3-0t64 libnss3 libnspr4 libasound2t64 libpulse0 libxss1 libxcursor1 libxinerama1 libxrandr2 libxi6 \
      libxkbcommon0 libxkbcommon-x11-0 libdbus-1-3 libfontconfig1 libfreetype6 libdrm2 libxcomposite1 \
      libxdamage1 libxfixes3 libatk-bridge2.0-0t64 libcups2t64 libxshmfence1 libxtst6 libsm6 libice6 libvulkan1 \
      libgstreamer1.0-0 libgstreamer-plugins-base1.0-0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
      x11vnc novnc websockify pulseaudio pulseaudio-utils \
 && rm -rf /var/lib/apt/lists/* \
 && (userdel -r ubuntu 2>/dev/null || true) \
 && useradd -m -u 1000 -s /bin/bash bunseki

COPY docker/viewer.tar.xz /tmp/viewer.tar.xz
RUN mkdir /opt/ibasho-viewer \
 && tar -xJf /tmp/viewer.tar.xz -C /opt/ibasho-viewer --strip-components=1 --no-same-owner \
 && rm /tmp/viewer.tar.xz \
 && test -x /opt/ibasho-viewer/bin/ibasho-viewer-bin

COPY pyproject.toml README.md LICENSE /tmp/bunseki/
COPY src /tmp/bunseki/src
ARG EXTRAS=mcp
RUN python3 -m venv /opt/bunseki \
 && /opt/bunseki/bin/pip install --no-cache-dir "/tmp/bunseki[$EXTRAS]" \
 && rm -rf /tmp/bunseki

COPY --chmod=755 docker/entrypoint.sh /usr/local/bin/bunseki-entrypoint
COPY --chmod=755 docker/login-view.sh /usr/local/bin/bunseki-login-view
# the login view's page: noVNC with pasting from the person's clipboard, served beside noVNC's own files
COPY --chmod=644 docker/bunseki.html /usr/share/novnc/bunseki.html
COPY docker/pulse.pa /etc/bunseki/pulse.pa

ENV PATH=/opt/bunseki/bin:$PATH \
    BUNSEKI_HOME=/home/bunseki/Bunseki \
    BUNSEKI_VIEWER=/opt/ibasho-viewer/ibasho-viewer \
    BUNSEKI_LOGIN_VIEW=/usr/local/bin/bunseki-login-view \
    PULSE_SERVER=unix:/tmp/bunseki-pulse/native XDG_RUNTIME_DIR=/tmp/bunseki-run \
    DISPLAY=:0
USER bunseki
WORKDIR /home/bunseki
# Everything that lasts: the config, the event log and pictures, the viewer's settings and saved login, its cache
VOLUME /home/bunseki
# 9380: `bunseki mcp` over WebSocket. 6180: the person's view of the screen while they log in (`bunseki login`)
EXPOSE 9380 6180
ENTRYPOINT ["tini", "--", "bunseki-entrypoint"]
