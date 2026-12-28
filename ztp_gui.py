import tkinter as tk
from tkinter import scrolledtext
import logging
import threading
import queue
import sys
from ztp_server import ZTPServerController

class QueueHandler(logging.Handler):
    """Class to send logging records to a queue"""
    def __init__(self, log_queue):
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record):
        self.log_queue.put(record)

class ZTPGuiApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Windows ZTP Server")
        self.root.geometry("800x600")
        
        # Controller
        self.controller = ZTPServerController()
        self.server_running = False

        # UI Elements
        self.create_widgets()
        
        # Logging Setup
        self.log_queue = queue.Queue()
        self.setup_logging()
        
        # Start polling log queue
        self.root.after(100, self.poll_log_queue)

    def create_widgets(self):
        # Top Frame for Controls
        control_frame = tk.Frame(self.root, pady=10)
        control_frame.pack(fill=tk.X)
        
        self.btn_start = tk.Button(control_frame, text="Start Server", command=self.start_server, bg="#4CAF50", fg="white", font=("Arial", 12, "bold"), width=15)
        self.btn_start.pack(side=tk.LEFT, padx=20)
        
        self.btn_stop = tk.Button(control_frame, text="Stop Server", command=self.stop_server, bg="#F44336", fg="white", font=("Arial", 12, "bold"), width=15, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, padx=20)
        
        self.lbl_status = tk.Label(control_frame, text="Status: STOPPED", fg="red", font=("Arial", 12))
        self.lbl_status.pack(side=tk.LEFT, padx=20)

        # Log Area
        log_frame = tk.Frame(self.root, padx=10, pady=5)
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(log_frame, text="Server Logs:", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        
        self.txt_log = scrolledtext.ScrolledText(log_frame, state='disabled', height=20)
        self.txt_log.pack(fill=tk.BOTH, expand=True)
        self.txt_log.tag_config('INFO', foreground='black')
        self.txt_log.tag_config('ERROR', foreground='red')
        self.txt_log.tag_config('WARNING', foreground='orange')

    def setup_logging(self):
        # Add our custom handler to the root logger
        handler = QueueHandler(self.log_queue)
        formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%H:%M:%S')
        handler.setFormatter(formatter)
        logging.getLogger().addHandler(handler)
        logging.getLogger().setLevel(logging.INFO)

    def poll_log_queue(self):
        try:
            while True:
                record = self.log_queue.get_nowait()
                msg = self.format_record(record)
                self.txt_log.configure(state='normal')
                self.txt_log.insert(tk.END, msg + '\n', record.levelname)
                self.txt_log.see(tk.END)
                self.txt_log.configure(state='disabled')
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.poll_log_queue)

    def format_record(self, record):
        formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s', datefmt='%H:%M:%S')
        return formatter.format(record)

    def start_server(self):
        if not self.server_running:
            try:
                self.controller.start()
                self.server_running = True
                self.update_ui_state(True)
                logging.info("Server started via GUI.")
            except Exception as e:
                logging.error(f"Failed to start server: {e}")

    def stop_server(self):
        if self.server_running:
            try:
                self.controller.stop()
                self.server_running = False
                self.update_ui_state(False)
                logging.info("Server stopped via GUI.")
            except Exception as e:
                logging.error(f"Failed to stop server: {e}")

    def update_ui_state(self, running):
        if running:
            self.btn_start.config(state=tk.DISABLED, bg="#a5d6a7") # Light green
            self.btn_stop.config(state=tk.NORMAL, bg="#F44336")
            self.lbl_status.config(text="Status: RUNNING", fg="green")
        else:
            self.btn_start.config(state=tk.NORMAL, bg="#4CAF50")
            self.btn_stop.config(state=tk.DISABLED, bg="#ef9a9a") # Light red
            self.lbl_status.config(text="Status: STOPPED", fg="red")

if __name__ == "__main__":
    root = tk.Tk()
    app = ZTPGuiApp(root)
    
    # Handle window close
    def on_closing():
        if app.server_running:
            app.stop_server()
        root.destroy()
        sys.exit(0)
        
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()
