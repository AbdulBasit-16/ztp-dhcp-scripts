import threading
import http.server
import socketserver
import socket
import logging
import os
import sys
from dhcp_server import DHCPServer

# Configuration
BIND_IP = "0.0.0.0" # Listen on all interfaces
SERVER_IP = "192.168.122.1" # The IP of this machine on the network
HTTP_PORT = 8080
SYSLOG_PORT = 514
DHCP_PORT = 67

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("ztp_server.log")
    ]
)
logger = logging.getLogger("ZTPServer")

class SyslogHandler(socketserver.BaseRequestHandler):
    def handle(self):
        data = bytes.decode(self.request[0].strip())
        socket = self.request[1]
        logger.info(f"[Syslog] {self.client_address[0]}: {data}")

class ZTPServerController:
    def __init__(self):
        self.threads = []
        self.running = False
        self.httpd = None
        self.syslog_server = None
        self.dhcp_server = None

    def start(self):
        if self.running:
            return
        
        self.running = True
        logger.info("Starting Windows ZTP Server Application...")
        
        # HTTP Server
        t_http = threading.Thread(target=self._start_http, daemon=True)
        t_http.start()
        self.threads.append(t_http)
        
        # Syslog Server
        t_syslog = threading.Thread(target=self._start_syslog, daemon=True)
        t_syslog.start()
        self.threads.append(t_syslog)
        
        # DHCP Server
        t_dhcp = threading.Thread(target=self._start_dhcp, daemon=True)
        t_dhcp.start()
        self.threads.append(t_dhcp)

    def stop(self):
        self.running = False
        logger.info("Stopping ZTP Server...")
        # Note: Python socket servers are blocking by default. 
        # Proper shutdown requires calling .shutdown() on the server objects.
        if self.httpd:
            self.httpd.shutdown()
        if self.syslog_server:
            self.syslog_server.shutdown()
        # DHCP server is a raw loop, we need to signal it to stop (not implemented in basic version)
        # For now, we rely on daemon threads dying when the main app closes, 
        # or we can just let them run until app exit.

    def _start_http(self):
        try:
            logger.info(f"HTTP Server serving from: {os.getcwd()}")
            handler = http.server.SimpleHTTPRequestHandler
            # Allow reuse address to restart quickly
            socketserver.TCPServer.allow_reuse_address = True
            self.httpd = socketserver.TCPServer((BIND_IP, HTTP_PORT), handler)
            logger.info(f"HTTP Server started on {BIND_IP}:{HTTP_PORT}")
            self.httpd.serve_forever()
        except Exception as e:
            logger.error(f"Failed to start HTTP Server: {e}")

    def _start_syslog(self):
        try:
            self.syslog_server = socketserver.UDPServer((BIND_IP, SYSLOG_PORT), SyslogHandler)
            logger.info(f"Syslog Server started on {BIND_IP}:{SYSLOG_PORT}")
            self.syslog_server.serve_forever()
        except Exception as e:
            logger.error(f"Failed to start Syslog Server: {e}")

    def _start_dhcp(self):
        try:
            self.dhcp_server = DHCPServer(
                server_ip=SERVER_IP,
                subnet_mask="255.255.255.0",
                router_ip=SERVER_IP,
                lease_time=28000,
                dynamic_range_start="192.168.122.2",
                dynamic_range_end="192.168.122.254"
            )
            # We need to modify DHCPServer to check self.running if we want clean stop
            self.dhcp_server.run()
        except Exception as e:
            logger.error(f"Failed to start DHCP Server: {e}")

if __name__ == "__main__":
    controller = ZTPServerController()
    controller.start()
    try:
        while True:
            pass
    except KeyboardInterrupt:
        controller.stop()
        sys.exit(0)
