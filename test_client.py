import socket
import sys
import time
import struct
import urllib.request

SERVER_IP = "127.0.0.1" # Testing locally
HTTP_PORT = 8080
SYSLOG_PORT = 514
DHCP_SERVER_PORT = 67
DHCP_CLIENT_PORT = 68

def test_http():
    print(f"[HTTP] Testing access to http://{SERVER_IP}:{HTTP_PORT}/xr.py ...")
    try:
        with urllib.request.urlopen(f"http://{SERVER_IP}:{HTTP_PORT}/xr.py") as response:
            content = response.read()
            print(f"[HTTP] Success! Read {len(content)} bytes.")
            return True
    except Exception as e:
        print(f"[HTTP] Failed: {e}")
        return False

def test_syslog():
    print(f"[Syslog] Sending test log to {SERVER_IP}:{SYSLOG_PORT} ...")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        message = "<14>Test Client: Hello ZTP Server!"
        sock.sendto(message.encode(), (SERVER_IP, SYSLOG_PORT))
        print("[Syslog] Sent.")
        sock.close()
        return True
    except Exception as e:
        print(f"[Syslog] Failed: {e}")
        return False

def test_dhcp():
    print(f"[DHCP] Attempting to discover DHCP server at {SERVER_IP}:{DHCP_SERVER_PORT} ...")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        
        try:
            sock.bind(('0.0.0.0', DHCP_CLIENT_PORT))
        except PermissionError:
            print("[DHCP] Skipping DHCP test: Permission denied binding to port 68 (Run as Admin).")
            return False
        except OSError:
             print("[DHCP] Skipping DHCP test: Port 68 in use (Native DHCP client running?).")
             return False

        # Build DHCPDISCOVER
        xid = 0x12345678
        mac_bytes = b'\x00\x11\x22\x33\x44\x55'
        
        # Header
        packet = struct.pack('!BBBBIHHIIII16s', 1, 1, 6, 0, xid, 0, 0, 0, 0, 0, 0, mac_bytes + b'\x00'*10)
        packet += b'\x00' * 192 # sname + file
        packet += b'\x63\x82\x53\x63' # Magic cookie
        
        # Options
        packet += struct.pack('!BBB', 53, 1, 1) # DHCP Discover
        packet += struct.pack('!B', 255) # End
        
        sock.settimeout(2)
        sock.sendto(packet, ('<broadcast>', DHCP_SERVER_PORT))
        print("[DHCP] Sent DHCPDISCOVER. Waiting for reply...")
        
        try:
            data, addr = sock.recvfrom(4096)
            print(f"[DHCP] Received {len(data)} bytes from {addr}")
            # We could parse it, but receiving anything is a success here
            return True
        except socket.timeout:
            print("[DHCP] Timed out waiting for reply.")
            return False
            
    except Exception as e:
        print(f"[DHCP] Failed: {e}")
        return False

if __name__ == "__main__":
    print("--- Starting ZTP Server Verification ---")
    
    # Note: HTTP might fail if run against localhost if the server is bound to specific IP, 
    # but we configured server to bind 0.0.0.0 so localhost should work.
    
    http_ok = test_http()
    syslog_ok = test_syslog()
    dhcp_ok = test_dhcp()
    
    print("\n--- Summary ---")
    print(f"HTTP: {'PASS' if http_ok else 'FAIL'}")
    print(f"Syslog: {'PASS' if syslog_ok else 'FAIL'}")
    print(f"DHCP: {'PASS' if dhcp_ok else 'SKIP/FAIL'}")
    
    if http_ok and syslog_ok:
        print("\nCore services are functional.")
    else:
        print("\nSome services failed.")
