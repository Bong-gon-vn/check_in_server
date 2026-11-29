
"""
ATTENDA - FIRST-TIME SETUP FOR XUBUNTU

Run this file once using Cursor's Run Python File button.

Tasks:
1. Find a compatible Python interpreter.
2. Create an isolated .venv.
3. Install backend dependencies.
4. Create local .env configuration.
5. Initialize SQLite without demo students.
6. Install frontend dependencies.
7. Build React frontend.
"""

from pathlib import Path
import os
import secrets
import shutil
import subprocess
import sys


# ============================================================
# PROJECT CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parent

VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "bin" / "python"

BACKEND_REQUIREMENTS = ROOT / "backend" / "requirements.txt"
FRONTEND_DIR = ROOT / "frontend"
PACKAGE_LOCK = FRONTEND_DIR / "package-lock.json"

ENV_EXAMPLE = ROOT / ".env.example"
ENV_FILE = ROOT / ".env"

MIN_PYTHON = (3, 11)
MAX_PYTHON = (3, 13)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def print_title(message):
    print()
    print("=" * 60)
    print(message)
    print("=" * 60)


def run_command(command, cwd=ROOT):
    print()
    print(">>", " ".join(str(x) for x in command))

    subprocess.run(
        command,
        cwd=cwd,
        check=True
    )


def get_python_version(executable):
    result = subprocess.run(
        [
            str(executable),
            "-c",
            "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
        ],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        return None

    try:
        major, minor = map(int, result.stdout.strip().split("."))
        return major, minor
    except ValueError:
        return None


def is_supported_python(version):
    if version is None:
        return False

    return MIN_PYTHON <= version <= MAX_PYTHON


def find_python():
    """
    Prefer Python 3.13, then 3.12, then 3.11.

    Do not accidentally use PlatformIO's Python 3.14
    environment as the backend environment.
    """

    candidates = []

    current_version = (
        sys.version_info.major,
        sys.version_info.minor
    )

    if is_supported_python(current_version):
        candidates.append(sys.executable)

    for version in ("3.13", "3.12", "3.11"):
        executable = shutil.which(f"python{version}")

        if executable:
            candidates.append(executable)

    checked = set()

    for executable in candidates:
        executable = str(executable)

        if executable in checked:
            continue

        checked.add(executable)

        version = get_python_version(executable)

        if is_supported_python(version):
            return executable, version

    return None, None


def check_node():
    node = shutil.which("node")
    npm = shutil.which("npm")

    if not node or not npm:
        raise RuntimeError(
            "Khong tim thay Node.js hoac npm.\n"
            "Can cai Node.js truoc khi setup frontend."
        )

    result = subprocess.run(
        [node, "--version"],
        capture_output=True,
        text=True,
        check=True
    )

    version = result.stdout.strip().lstrip("v")
    major = int(version.split(".")[0])

    if major < 18:
        raise RuntimeError(
            f"Node.js {version} qua cu. Can Node.js >= 18."
        )

    print(f"[OK] Node.js: {version}")
    print(f"[OK] npm: {npm}")


def create_virtual_environment():
    if VENV_DIR.exists():
        if not VENV_PYTHON.exists():
            raise RuntimeError(
                ".venv da ton tai nhung khong co Python hop le.\n"
                "Hay kiem tra thu muc .venv truoc khi tiep tuc."
            )

        version = get_python_version(VENV_PYTHON)

        if not is_supported_python(version):
            raise RuntimeError(
                f"Python trong .venv khong duoc ho tro: {version}"
            )

        print(f"[OK] Reusing existing .venv - Python {version}")
        return

    executable, version = find_python()

    if not executable:
        raise RuntimeError(
            "Khong tim thay Python 3.11, 3.12 hoac 3.13.\n"
            "May ban co Python 3.13 nhung can kiem tra lai lenh python3.13."
        )

    print(f"[OK] Selected Python: {executable}")
    print(f"[OK] Version: {version}")

    print("\nCreating virtual environment...")

    run_command([
        executable,
        "-m",
        "venv",
        str(VENV_DIR)
    ])

    if not VENV_PYTHON.exists():
        raise RuntimeError(
            "Khong tao duoc .venv/bin/python."
        )

    print("[OK] Virtual environment created.")


def update_env_value(lines, key, value):
    prefix = key + "="

    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = prefix + value
            return

    lines.append(prefix + value)


def create_environment_file():
    if ENV_FILE.exists():
        print("[OK] .env already exists. Keeping existing configuration.")
        return

    if not ENV_EXAMPLE.exists():
        raise RuntimeError(
            "Khong tim thay .env.example trong project."
        )

    lines = ENV_EXAMPLE.read_text(
        encoding="utf-8"
    ).splitlines()

    admin_password = secrets.token_urlsafe(18)
    app_secret = secrets.token_urlsafe(48)
    device_token = secrets.token_urlsafe(32)

    update_env_value(lines, "ADMIN_USERNAME", "admin")
    update_env_value(lines, "ADMIN_PASSWORD", admin_password)
    update_env_value(lines, "APP_SECRET", app_secret)
    update_env_value(lines, "DEVICE_TOKEN", device_token)
    update_env_value(lines, "DEMO_MODE", "false")

    ENV_FILE.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )

    try:
        ENV_FILE.chmod(0o600)
    except OSError:
        pass

    print("[OK] Created .env")
    print()
    print("ADMIN LOGIN INFORMATION")
    print("-----------------------")
    print("Username:", "admin")
    print("Password:", admin_password)
    print()
    print("Device token is stored in .env.")
    print("Do not upload .env to GitHub.")
    print("Save the admin password before closing this window.")


# ============================================================
# MAIN SETUP
# ============================================================

def main():

    print_title("ATTENDA - XUBUNTU SETUP")

    print("Project:", ROOT)

    # --------------------------------------------------------
    # 1. Check required files
    # --------------------------------------------------------

    print_title("STEP 1 - CHECK PROJECT FILES")

    required_files = [
        BACKEND_REQUIREMENTS,
        PACKAGE_LOCK,
        ENV_EXAMPLE,
        ROOT / "database" / "setup.py",
        ROOT / "database" / "schema.sql",
    ]

    for file in required_files:
        if not file.exists():
            raise RuntimeError(
                f"Missing required file: {file}"
            )

        print("[OK]", file.relative_to(ROOT))

    # --------------------------------------------------------
    # 2. Check Node.js
    # --------------------------------------------------------

    print_title("STEP 2 - CHECK NODE.JS")

    check_node()

    # --------------------------------------------------------
    # 3. Create Python virtual environment
    # --------------------------------------------------------

    print_title("STEP 3 - CREATE PYTHON ENVIRONMENT")

    create_virtual_environment()

    # --------------------------------------------------------
    # 4. Create .env
    # --------------------------------------------------------

    print_title("STEP 4 - CONFIGURE ENVIRONMENT")

    create_environment_file()

    # --------------------------------------------------------
    # 5. Install Python dependencies
    # --------------------------------------------------------

    print_title("STEP 5 - INSTALL BACKEND DEPENDENCIES")

    run_command([
        str(VENV_PYTHON),
        "-m",
        "pip",
        "install",
        "--upgrade",
        "pip"
    ])

    run_command([
        str(VENV_PYTHON),
        "-m",
        "pip",
        "install",
        "-r",
        str(BACKEND_REQUIREMENTS)
    ])

    print("[OK] Backend dependencies installed.")

    # --------------------------------------------------------
    # 6. Initialize SQLite
    # --------------------------------------------------------

    print_title("STEP 6 - INITIALIZE DATABASE")

    run_command([
        str(VENV_PYTHON),
        "-m",
        "database.setup",
        "--empty"
    ])

    print("[OK] SQLite initialized.")
    print("No demo students or attendance records were inserted.")

    # --------------------------------------------------------
    # 7. Install frontend dependencies
    # --------------------------------------------------------

    print_title("STEP 7 - INSTALL FRONTEND DEPENDENCIES")

    run_command([
        "npm",
        "ci",
        "--no-audit",
        "--no-fund"
    ], cwd=FRONTEND_DIR)

    print("[OK] Frontend dependencies installed.")

    # --------------------------------------------------------
    # 8. Build React
    # --------------------------------------------------------

    print_title("STEP 8 - BUILD FRONTEND")

    run_command([
        "npm",
        "run",
        "build"
    ], cwd=FRONTEND_DIR)

    dist_index = FRONTEND_DIR / "dist" / "index.html"

    if not dist_index.exists():
        raise RuntimeError(
            "Frontend build completed but dist/index.html is missing."
        )

    print("[OK] React frontend built.")

    # --------------------------------------------------------
    # FINISHED
    # --------------------------------------------------------

    print_title("SETUP COMPLETED")

    print("Python environment:")
    print(VENV_DIR)

    print()
    print("Database:")
    print(ROOT / "database" / "attendance.db")

    print()
    print("Next step:")
    print("Create main.py and run it using Cursor.")

    print()
    print("Setup can be run again safely.")
    print("Existing .env will not be overwritten.")
    print("Existing database records will be preserved.")


if __name__ == "__main__":

    try:
        main()

    except subprocess.CalledProcessError as error:
        print_title("SETUP FAILED")
        print("Command failed:", error.cmd)
        print("Exit code:", error.returncode)
        print("Please send the complete error log.")

        sys.exit(1)

    except KeyboardInterrupt:
        print("\nSetup cancelled by user.")
        sys.exit(130)

    except Exception as error:
        print_title("SETUP FAILED")
        print(error)

        sys.exit(1)
