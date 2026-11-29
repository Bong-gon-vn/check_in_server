"""
ATTENDA - WINDOWS 11 MAIN SERVER

Run with:
    py -3.13 main_windows.py

The launcher switches to the project's Windows virtual environment,
loads .env, validates security settings, starts FastAPI, and opens
the local dashboard. The server listens on 0.0.0.0 for LAN devices.
"""

from pathlib import Path
import ipaddress
import os
import socket
import subprocess
import sys
import threading
import webbrowser

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
ENV_FILE = ROOT / ".env"

HOST = "0.0.0.0"
PORT = 8000
LOCAL_URL = f"http://127.0.0.1:{PORT}"


def print_title(message):
    print()
    print("=" * 60)
    print(message)
    print("=" * 60)


def activate_project_environment():
    if not VENV_PYTHON.exists():
        raise RuntimeError(
            "Windows virtual environment not found.\n"
            "Run: py -3.13 setup_windows.py"
        )

    current_prefix = os.path.normcase(str(Path(sys.prefix).resolve()))
    expected_prefix = os.path.normcase(str(VENV_DIR.resolve()))

    if current_prefix != expected_prefix:
        print("[INFO] Switching to the project Windows virtual environment...")
        completed = subprocess.run(
            [str(VENV_PYTHON), str(Path(__file__).resolve())],
            cwd=ROOT,
            check=False,
        )
        raise SystemExit(completed.returncode)

    print("[OK] Using project virtual environment.")
    print("[OK] Python:", sys.executable)


def load_configuration():
    if not ENV_FILE.exists():
        raise RuntimeError(
            ".env not found.\n"
            "Run setup_windows.py first."
        )

    from dotenv import load_dotenv, dotenv_values

    config = dotenv_values(ENV_FILE)
    required = [
        "ADMIN_USERNAME",
        "ADMIN_PASSWORD",
        "APP_SECRET",
        "DEVICE_TOKEN",
        "DEMO_MODE",
    ]

    missing = [key for key in required if not config.get(key)]
    if missing:
        raise RuntimeError(
            "Missing configuration in .env: " + ", ".join(missing)
        )

    password = config["ADMIN_PASSWORD"]
    secret = config["APP_SECRET"]
    device_token = config["DEVICE_TOKEN"]

    if password in ("admin", "password", "attenda123"):
        raise RuntimeError("ADMIN_PASSWORD is still using a default password.")

    if len(secret) < 32:
        raise RuntimeError("APP_SECRET must contain at least 32 characters.")

    if len(device_token) < 20:
        raise RuntimeError("DEVICE_TOKEN must contain at least 20 characters.")

    if config["DEMO_MODE"].lower() in ("true", "1", "yes"):
        raise RuntimeError(
            "DEMO_MODE is enabled. Set DEMO_MODE=false in .env."
        )

    load_dotenv(ENV_FILE, override=True)
    print("[OK] .env loaded")
    print("[OK] Security configuration valid")
    print("[OK] DEMO_MODE disabled")


def get_lan_ip():
    # UDP connect selects the local interface used by the default route.
    # It does not send an application packet to the destination.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            address = sock.getsockname()[0]
            if address and not address.startswith("127."):
                return address
    except OSError:
        pass

    # Windows fallback for machines without a usable default route.
    try:
        candidates = []
        for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = item[4][0]
            parsed = ipaddress.ip_address(address)
            if parsed.is_private and not parsed.is_loopback and not parsed.is_link_local:
                candidates.append(address)

        # Prefer common Wi-Fi/Ethernet LAN ranges over virtual adapters.
        for prefix in ("192.168.", "10."):
            for address in candidates:
                if address.startswith(prefix):
                    return address

        for address in candidates:
            return address
    except (OSError, ValueError):
        pass

    return None


def start_server():
    import uvicorn

    lan_ip = get_lan_ip()

    print_title("ATTENDA WINDOWS SERVER")
    print("Project:", ROOT)
    print("Python:", sys.executable)
    print()
    print("SERVER INFORMATION")
    print("------------------")
    print("Host:", HOST)
    print("Port:", PORT)
    print()
    print("DASHBOARD")
    print("Local:", LOCAL_URL)

    if lan_ip:
        print("LAN:  ", f"http://{lan_ip}:{PORT}")
    else:
        print("LAN IP: Cannot determine automatically")

    print()
    print("API DOCUMENTATION")
    print(f"{LOCAL_URL}/docs")
    print()
    print("Database:")
    print(ROOT / "database" / "attendance.db")
    print()
    print("SECURITY")
    print("--------")
    print("Admin credentials: stored in .env")
    print("Device token: stored in .env")
    print("Allow port 8000 on Windows Firewall Private networks if LAN access is needed.")
    print("Do not expose port 8000 to the Internet.")
    print("Do not configure router port forwarding.")

    print_title("SERVER STARTING")

    threading.Timer(2.0, lambda: webbrowser.open(LOCAL_URL)).start()

    uvicorn.run(
        "backend.app.main:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_level="info",
    )


def main():
    print_title("ATTENDA - WINDOWS MAIN")
    activate_project_environment()
    load_configuration()
    start_server()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[INFO] Server stopped.")
    except SystemExit:
        raise
    except Exception as error:
        print_title("SERVER ERROR")
        print(error)
        sys.exit(1)
