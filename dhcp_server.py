import socket
import struct
import logging

# DHCP Constants
DHCP_DISCOVER = 1
DHCP_OFFER = 2
DHCP_REQUEST = 3
DHCP_ACK = 5

# DHCP Options
OPTION_SUBNET_MASK = 1
OPTION_ROUTER = 3
OPTION_DNS_SERVER = 6
OPTION_HOST_NAME = 12
OPTION_DOMAIN_NAME = 15
OPTION_BROADCAST_ADDRESS = 28
OPTION_REQUESTED_IP = 50
OPTION_LEASE_TIME = 51
OPTION_MESSAGE_TYPE = 53
OPTION_SERVER_IDENTIFIER = 54
OPTION_PARAMETER_REQUEST_LIST = 55
OPTION_VENDOR_CLASS_ID = 60
OPTION_USER_CLASS = 77
OPTION_BOOTFILE_NAME = 67
OPTION_END = 255

class DHCPServer:
    def __init__(self, server_ip, subnet_mask, router_ip, lease_time, dynamic_range_start, dynamic_range_end):
        self.server_ip = server_ip
        self.subnet_mask = subnet_mask
        self.router_ip = router_ip
        self.lease_time = lease_time
        self.dynamic_range_start = struct.unpack('!I', socket.inet_aton(dynamic_range_start))[0]
        self.dynamic_range_end = struct.unpack('!I', socket.inet_aton(dynamic_range_end))[0]
        self.current_ip = self.dynamic_range_start
        self.leases = {} # MAC -> IP
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.logger = logging.getLogger('DHCPServer')

    def run(self):
        try:
            self.sock.bind(('0.0.0.0', 67))
        except Exception as e:
            self.logger.error(f"Failed to bind to port 67: {e}. Make sure you are running as Administrator.")
            return

        self.logger.info(f"DHCP Server listening on 0.0.0.0:67 (Server IP: {self.server_ip})")

        while True:
            try:
                data, addr = self.sock.recvfrom(4096)
                self.handle_packet(data, addr)
            except Exception as e:
                self.logger.error(f"Error handling packet: {e}")

    def handle_packet(self, data, addr):
        # Basic parsing of DHCP packet
        # Format: OP (1), HTYPE (1), HLEN (1), HOPS (1), XID (4), SECS (2), FLAGS (2), CIADDR (4), YIADDR (4), SIADDR (4), GIADDR (4), CHADDR (16), SNAME (64), FILE (128), OPTIONS (var)
        if len(data) < 240:
            return

        op, htype, hlen, hops, xid, secs, flags, ciaddr, yiaddr, siaddr, giaddr, chaddr = struct.unpack('!BBBBIHHIIII16s', data[:44])
        
        mac_bytes = chaddr[:hlen]
        mac_address = ':'.join('%02x' % b for b in mac_bytes)
        
        # Parse Options
        options = self.parse_options(data[240:])
        msg_type = options.get(OPTION_MESSAGE_TYPE)
        
        if not msg_type:
            return

        self.logger.info(f"Received DHCP Message Type {msg_type[0]} from {mac_address}")

        if msg_type[0] == DHCP_DISCOVER:
            self.handle_discover(xid, mac_bytes, options)
        elif msg_type[0] == DHCP_REQUEST:
            self.handle_request(xid, mac_bytes, options)

    def parse_options(self, data):
        options = {}
        i = 0
        while i < len(data):
            opt_code = data[i]
            if opt_code == OPTION_END:
                break
            if opt_code == 0: # PAD
                i += 1
                continue
            
            opt_len = data[i+1]
            opt_val = data[i+2:i+2+opt_len]
            options[opt_code] = opt_val
            i += 2 + opt_len
        return options

    def get_ip_for_mac(self, mac_bytes):
        mac_str = ':'.join('%02x' % b for b in mac_bytes)
        if mac_str in self.leases:
            return self.leases[mac_str]
        
        # Simple sequential allocation
        new_ip_int = self.current_ip
        if new_ip_int > self.dynamic_range_end:
            new_ip_int = self.dynamic_range_start # Wrap around (very basic)
            self.current_ip = self.dynamic_range_start
        
        self.current_ip += 1
        ip_str = socket.inet_ntoa(struct.pack('!I', new_ip_int))
        self.leases[mac_str] = ip_str
        return ip_str

    def handle_discover(self, xid, mac_bytes, options):
        client_ip = self.get_ip_for_mac(mac_bytes)
        self.send_packet(DHCP_OFFER, xid, mac_bytes, client_ip, options)

    def handle_request(self, xid, mac_bytes, options):
        requested_ip_bytes = options.get(OPTION_REQUESTED_IP)
        if requested_ip_bytes:
            requested_ip = socket.inet_ntoa(requested_ip_bytes)
        else:
            requested_ip = self.get_ip_for_mac(mac_bytes)
            
        self.leases[':'.join('%02x' % b for b in mac_bytes)] = requested_ip
        self.send_packet(DHCP_ACK, xid, mac_bytes, requested_ip, options)

    def send_packet(self, msg_type, xid, mac_bytes, client_ip, client_options):
        # Construct packet
        op = 2 # BOOTREPLY
        htype = 1 # Ethernet
        hlen = 6
        hops = 0
        secs = 0
        flags = 0
        ciaddr = 0
        yiaddr = struct.unpack('!I', socket.inet_aton(client_ip))[0]
        siaddr = struct.unpack('!I', socket.inet_aton(self.server_ip))[0]
        giaddr = 0
        chaddr = mac_bytes + b'\x00' * (16 - len(mac_bytes))
        
        header = struct.pack('!BBBBIHHIIII16s', op, htype, hlen, hops, xid, secs, flags, ciaddr, yiaddr, siaddr, giaddr, chaddr)
        sname = b'\x00' * 64
        file = b'\x00' * 128
        
        # Determine bootfile based on vendor class (Logic from dhcpd.conf)
        bootfile = b""
        vendor_class = client_options.get(OPTION_VENDOR_CLASS_ID, b"").decode('utf-8', errors='ignore')
        user_class = client_options.get(OPTION_USER_CLASS, b"").decode('utf-8', errors='ignore')
        
        # Logic from dhcpd.conf.txt
        # if exists user-class and option user-class = "iPXE"
        if "iPXE" in user_class:
             if "N540X-6Z18G-SYS-A" in vendor_class:
                 bootfile = f"http://{self.server_ip}:8080/ncs540l-aarch64-7.8.1.iso".encode()
             else:
                 bootfile = f"http://{self.server_ip}:8080/asr9k-mini-x64-7.11.2.iso".encode()
        # else if exists user-class and option user-class = "xr-config"
        elif "xr-config" in user_class:
            if "N540X-6Z18G-SYS-A" in vendor_class:
                bootfile = f"http://{self.server_ip}:8080/xr.py".encode()
            else:
                bootfile = f"http://{self.server_ip}:8080/xr_mpls.py".encode()
        
        # If bootfile is set, put it in the option or the file field. 
        # Standard ZTP usually looks at option 67 (Bootfile Name)
        
        magic_cookie = b'\x63\x82\x53\x63'
        
        opts = b''
        opts += struct.pack('!BB', OPTION_MESSAGE_TYPE, 1) + bytes([msg_type])
        opts += struct.pack('!BB', OPTION_SUBNET_MASK, 4) + socket.inet_aton(self.subnet_mask)
        opts += struct.pack('!BB', OPTION_ROUTER, 4) + socket.inet_aton(self.router_ip)
        opts += struct.pack('!BB', OPTION_SERVER_IDENTIFIER, 4) + socket.inet_aton(self.server_ip)
        opts += struct.pack('!BB', OPTION_LEASE_TIME, 4) + struct.pack('!I', self.lease_time)
        
        if bootfile:
            opts += struct.pack('!BB', OPTION_BOOTFILE_NAME, len(bootfile)) + bootfile
            self.logger.info(f"Assigned bootfile: {bootfile.decode()}")

        opts += struct.pack('!B', OPTION_END)
        
        packet = header + sname + file + magic_cookie + opts
        
        # Send broadcast (255.255.255.255)
        dest = ('<broadcast>', 68)
        try:
            self.sock.sendto(packet, dest)
            self.logger.info(f"Sent {('OFFER' if msg_type == DHCP_OFFER else 'ACK')} to {client_ip}")
        except Exception as e:
            self.logger.error(f"Failed to send packet: {e}")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    # Configuration from dhcpd.conf.txt
    # subnet 192.168.122.0 netmask 255.255.255.0
    # range 192.168.122.2 192.168.122.254
    # option routers 192.168.122.1
    
    server = DHCPServer(
        server_ip="192.168.122.1",
        subnet_mask="255.255.255.0",
        router_ip="192.168.122.1",
        lease_time=28000,
        dynamic_range_start="192.168.122.2",
        dynamic_range_end="192.168.122.254"
    )
    server.run()
