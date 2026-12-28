# ZTP & DHCP Provisioning Server

Python-based **Zero Touch Provisioning (ZTP)** toolkit designed for lab and enterprise network device onboarding (e.g., Cisco IOS XR platforms such as NCS 540 and ASR 9000). Combines a custom DHCP server, HTTP file server, Syslog listener, and a Tkinter desktop GUI into a single Windows-friendly application.

## Components
| File | Description |
| --- | --- |
| `ztp_server.py` | Multi-threaded server controller running HTTP (`8080`), Syslog (`514/UDP`), and DHCP (`67/UDP`) services with file and console logging. |
| `dhcp_server.py` | Lightweight raw-socket DHCP server handling `DISCOVER` / `OFFER` / `REQUEST` / `ACK` and vendor/user-class bootfile selection (`iPXE` and `xr-config`). |
| `ztp_gui.py` | Tkinter GUI wrapper with start/stop controls and a live log viewer fed via a thread-safe queue handler. |
| `test_client.py` | Local smoke-test script for verifying HTTP script delivery, Syslog, and DHCP reachability against `127.0.0.1`. |
| `dhcpd.conf.txt` | Reference ISC `dhcpd.conf` snippet showing `iPXE` / `xr-config` bootfile matching rules for NCS 540 and ASR 9000 devices. |
| `ZTP_Server_App.spec` | PyInstaller specification for packaging the GUI into a standalone Windows executable. |

## Usage

Run the GUI directly with Python 3:

```bash
python ztp_gui.py
```

Or run the headless server controller:

```bash
python ztp_server.py
```

To verify HTTP delivery locally:

```bash
python test_client.py
```

> **Note:** Binding to UDP ports `67` (DHCP) and `514` (Syslog) typically requires administrator/elevated privileges. Adjust `SERVER_IP` in `ztp_server.py` to match your lab interface IP before serving devices.

## Packaging (Optional)

```bash
pip install pyinstaller
pyinstaller ZTP_Server_App.spec
```

> **Security Note:** Environment-specific device-side provisioning scripts (such as `xr.py`) and compiled binaries/logs (`*.exe`, `*.log`) are intentionally excluded via `.gitignore` so no router credentials or password hashes are published.
