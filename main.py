
"""
ATTENDA - MAIN SERVER
Xubuntu / Linux

Run this file using Cursor's Run Python File button.

Automatically:
- Switch to project .venv
- Load .env
- Check security configuration
- Start FastAPI
- Serve React dashboard
- Open browser
- Allow LAN connections
"""

from pathlib import Path
import os
import sys
import socket
import subprocess
import threading
import webbrowser


# ============================================================
# PROJECT CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parent

VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "bin" / "python"

ENV_FILE = ROOT / ".env"

HOST = "0.0.0.0"
PORT = 8000

LOCAL_URL = f"http://127.0.0.1:{PORT}"


# ============================================================
# DISPLAY
# ============================================================

def print_title(message):
    print()
    print("=" * 60)
    print(message)
    print("=" * 60)


# ============================================================
# PYTHON ENVIRONMENT
# ============================================================


def activate_project_environment():

    if not VENV_PYTHON.exists():
        raise RuntimeError(
            "Khong tim thay .venv.\n"
            "Hay chay setup.py truoc."
        )

    # Không dùng resolve() cho đường dẫn Python trong venv.
    # Giữ nguyên symlink để Python nhận diện pyvenv.cfg.
    expected = VENV_PYTHON

    current_prefix = Path(sys.prefix).resolve()
    expected_prefix = VENV_DIR.resolve()

    if current_prefix != expected_prefix:

        print("[INFO] Switching to project virtual environment...")
        print("[INFO] Python:", expected)

        os.execv(
            str(expected),
            [
                str(expected),
                str(Path(__file__).resolve())
            ]
        )

    print("[OK] Using project virtual environment.")
    print("[OK] Python:", sys.executable)



# ============================================================
# ENVIRONMENT CONFIGURATION
# ============================================================

def load_configuration():

    if not ENV_FILE.exists():
        raise RuntimeError(
            "Khong tim thay file .env.\n"
            "Hay chay setup.py truoc."
        )

    from dotenv import load_dotenv, dotenv_values

    config = dotenv_values(ENV_FILE)

    required = [
        "ADMIN_USERNAME",
        "ADMIN_PASSWORD",
        "APP_SECRET",
        "DEVICE_TOKEN",
        "DEMO_MODE"
    ]

    missing = [
        key for key in required
        if not config.get(key)
    ]

    if missing:
        raise RuntimeError(
            "Thieu cau hinh trong .env: "
            + ", ".join(missing)
        )

    password = config["ADMIN_PASSWORD"]
    secret = config["APP_SECRET"]
    device_token = config["DEVICE_TOKEN"]

    if password in ("admin", "password", "attenda123"):
        raise RuntimeError(
            "ADMIN_PASSWORD dang su dung mat khau mac dinh."
        )

    if len(secret) < 32:
        raise RuntimeError(
            "APP_SECRET phai co it nhat 32 ky tu."
        )

    if len(device_token) < 20:
        raise RuntimeError(
            "DEVICE_TOKEN phai co it nhat 20 ky tu."
        )

    if config["DEMO_MODE"].lower() in ("true", "1", "yes"):
        raise RuntimeError(
            "DEMO_MODE dang bat.\n"
            "Hay dat DEMO_MODE=false trong .env "
            "de tranh tao du lieu demo."
        )

    # Load .env before importing FastAPI application.
    load_dotenv(ENV_FILE, override=True)

    print("[OK] .env loaded")
    print("[OK] Security configuration valid")
    print("[OK] DEMO_MODE disabled")


# ============================================================
# NETWORK INFORMATION
# ============================================================

def get_lan_ip():

    # Determine the IP used by the default network route.
    try:

        with socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        ) as sock:

            sock.connect(("8.8.8.8", 80))

            ip = sock.getsockname()[0]

            if not ip.startswith("127."):
                return ip

    except OSError:
        pass

    # Fallback: hostname -I
    try:

        result = subprocess.run(
            ["hostname", "-I"],
            capture_output=True,
            text=True,
            check=True
        )

        addresses = result.stdout.split()

        for ip in addresses:

            if not ip.startswith("127.") and not ip.startswith("169.254."):
                return ip

    except (OSError, subprocess.CalledProcessError):
        pass

    return None


# ============================================================
# START SERVER
# ============================================================

def start_server():

    import uvicorn

    lan_ip = get_lan_ip()

    print_title("ATTENDA SERVER")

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
    print("Do not expose port 8000 to the Internet.")
    print("Do not configure router port forwarding.")

    print_title("SERVER STARTING")

    # Open dashboard after the server has time to start.
    threading.Timer(
        2.0,
        lambda: webbrowser.open(LOCAL_URL)
    ).start()

    uvicorn.run(
        "backend.app.main:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_level="info"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print_title("ATTENDA - MAIN")

    activate_project_environment()

    load_configuration()

    start_server()


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\n[INFO] Server stopped.")

    except Exception as error:
        print_title("SERVER ERROR")
        print(error)
        sys.exit(1)
