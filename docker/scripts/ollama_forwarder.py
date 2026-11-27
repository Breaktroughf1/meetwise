#!/usr/bin/env python3
"""Lightweight TCP bridge allowing Docker containers to access Ollama on 127.0.0.1:11434.
Zero external dependencies, runs as non-root user.
"""

import re
import select
import signal
import socket
import subprocess
import sys
import threading


def discover_docker_hosts() -> list[str]:
    """Auto-discover IPv4 addresses of docker0 and br-* bridge interfaces."""
    hosts: list[str] = []
    try:
        out = subprocess.check_output(["ip", "-4", "-o", "addr", "show"], text=True)
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 4 and (parts[1] == "docker0" or parts[1].startswith("br-")):
                ip = parts[3].split("/")[0]
                if re.match(r"^\d+\.\d+\.\d+\.\d+$", ip) and ip not in hosts:
                    hosts.append(ip)
    except Exception:
        pass
    return hosts or ["172.17.0.1", "172.18.0.1", "172.19.0.1"]


def _pipe(source: socket.socket, destination: socket.socket) -> None:
    try:
        while True:
            r, _, _ = select.select([source, destination], [], [])
            if source in r:
                data = source.recv(65536)
                if not data:
                    break
                destination.sendall(data)
            if destination in r:
                data = destination.recv(65536)
                if not data:
                    break
                source.sendall(data)
    except Exception:
        pass
    finally:
        source.close()
        destination.close()


def run_bridge(listen_hosts: list[str], port: int = 11434, target_host: str = "127.0.0.1") -> None:
    listeners = []
    for host in listen_hosts:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((host, port))
            s.listen(64)
            listeners.append((host, s))
            print(f"Bridging {host}:{port} -> {target_host}:{port}")
        except Exception as exc:
            print(f"Could not bind to {host}:{port}: {exc}")

    if not listeners:
        print("No listening sockets could be created.")
        return

    def accept_loop(sock: socket.socket):
        while True:
            try:
                client, _ = sock.accept()
                target = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                target.connect((target_host, port))
                threading.Thread(target=_pipe, args=(client, target), daemon=True).start()
            except Exception:
                pass

    threads = []
    for host, sock in listeners:
        t = threading.Thread(target=accept_loop, args=(sock,), daemon=True)
        t.start()
        threads.append(t)

    for t in threads:
        t.join()


if __name__ == "__main__":
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    hosts = sys.argv[1:] if len(sys.argv) > 1 else discover_docker_hosts()
    try:
        run_bridge(hosts)
    except KeyboardInterrupt:
        sys.exit(0)
