# A disposable stand-in for the server: clean Ubuntu with systemd and its own Docker daemon.
FROM ubuntu:24.04
# Behind a proxy that inspects TLS, its certificate comes in as a build secret and apt switches to HTTPS.
RUN --mount=type=secret,id=ca,target=/run/ca.crt,mode=0444 \
  if [ -s /run/ca.crt ]; then \
    sed -i 's|http://|https://|' /etc/apt/sources.list.d/ubuntu.sources; \
    echo 'Acquire::https::CAInfo "/run/ca.crt";' > /etc/apt/apt.conf.d/90ca; \
  fi \
  && apt-get update -q \
  && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends \
     systemd systemd-sysv dbus docker.io docker-compose-v2 python3 curl iproute2 iptables ca-certificates dosfstools \
  && rm -rf /var/lib/apt/lists/* /etc/apt/apt.conf.d/90ca \
  && systemctl mask systemd-resolved systemd-networkd getty.target console-getty.service \
  && mkdir -p /etc/docker && echo '{"insecure-registries":["172.17.0.1:5000"],"storage-driver":"overlay2"}' > /etc/docker/daemon.json
VOLUME /var/lib/docker
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
