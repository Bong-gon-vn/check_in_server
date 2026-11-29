"""
ATTENDA - FIRST-TIME SETUP FOR WINDOWS 11

Run from the project root:
    py -3.13 setup_windows.py

Creates a Windows .venv, installs backend/frontend dependencies,
creates .env only when missing, initializes SQLite without demo data,
and builds the React dashboard.
"""

from pathlib import Path
import os
import secrets
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"

BACKEND_REQUIREMENTS = ROOT / "backend" / "requirements.txt"
FRONTEND_DIR = ROOT / "frontend"
PACKAGE_LOCK = FRONTEND_DIR / "package-lock.json"
ENV_EXAMPLE = ROOT / ".env.example"
ENV_FILE = ROOT / ".env"

MIN_PYTHON = (3, 11)
MAX_PYTHON = (3, 13)

NPM_EXECUTABLE = None


def print_title(message):
    print()
    print("=" * 60)
    print(message)
    print("=" * 60)


def is_supported_python(version):
    return version is not None and MIN_PYTHON <= version <= MAX_PYTHON


def get_python_version(command):
    try:
        result = subprocess.run(
            [*command, "-c",
             "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None

    if result.returncode != 0:
        return None

    try:
        major, minor = map(int, result.stdout.strip().split("."))
        return major, minor
    except ValueError:
        return None


def find_python():
    current_version = (sys.version_info.major, sys.version_info.minor)
    if is_supported_python(current_version):
        return [sys.executable], current_version

    # Prefer the Windows Python Launcher so a newer unsupported Python
    # installation (for example 3.14) does not get selected accidentally.
    launcher = shutil.which("py")
    if launcher:
        for version in ("3.13", "3.12", "3.11"):
            command = [launcher, f"-{version}"]
            detected = get_python_version(command)
            if is_supported_python(detected):
                return command, detected

    # Fallback for installations without the Python Launcher.
    candidates = []
    for name in ("python3.13", "python3.12", "python3.11", "python"):
        executable = shutil.which(name)
        if executable:
            candidates.append([executable])

    checked = set()
    for command in candidates:
        key = tuple(command)
        if key in checked:
            continue
        checked.add(key)
        detected = get_python_version(command)
        if is_supported_python(detected):
            return command, detected

    return None, None


def run_npm(arguments, cwd=ROOT, capture_output=False):
    if not NPM_EXECUTABLE:
        raise RuntimeError("npm was not found. Install Node.js LTS first.")

    command = [NPM_EXECUTABLE, *[str(item) for item in arguments]]

    if os.name == "nt":
        # npm is normally provided as npm.cmd on Windows.
        # cmd.exe is required to execute the .cmd wrapper reliably.
        command_line = subprocess.list2cmdline(command)
        return subprocess.run(
            command_line,
            cwd=cwd,
            check=True,
            shell=True,
            capture_output=capture_output,
            text=capture_output,
        )

    return subprocess.run(
        command,
        cwd=cwd,
        check=True,
        capture_output=capture_output,
        text=capture_output,
    )


def check_node():
    global NPM_EXECUTABLE

    node = shutil.which("node.exe") or shutil.which("node")
    NPM_EXECUTABLE = (
        shutil.which("npm.cmd")
        or shutil.which("npm")
    )

    if not node or not NPM_EXECUTABLE:
        raise RuntimeError(
            "Node.js or npm was not found.\n"
            "Install Node.js LTS (version 18 or newer), then reopen PowerShell."
        )

    result = subprocess.run(
        [node, "--version"],
        capture_output=True,
        text=True,
        check=True,
    )

    version = result.stdout.strip().lstrip("v")
    try:
        major = int(version.split(".")[0])
    except ValueError:
        raise RuntimeError(f"Cannot parse Node.js version: {version}")

    if major < 18:
        raise RuntimeError(f"Node.js {version} is too old. Node.js >= 18 is required.")

    npm_result = run_npm(["--version"], capture_output=True)
    print("[OK] Node.js:", version)
    print("[OK] npm:", npm_result.stdout.strip())


def run_command(command, cwd=ROOT):
    command = [str(item) for item in command]
    print()
    print(">>", " ".join(command))

    if command and command[0] == "npm":
        run_npm(command[1:], cwd=cwd)
    else:
        subprocess.run(command, cwd=cwd, check=True)


def create_virtual_environment():
    if VENV_DIR.exists():
        if VENV_PYTHON.exists():
            version = get_python_version([str(VENV_PYTHON)])
            if is_supported_python(version):
                print(f"[OK] Reusing Windows .venv - Python {version[0]}.{version[1]}")
                return

            print("[WARN] Existing Windows .venv has an unsupported/corrupt Python.")
        else:
            print("[WARN] Existing .venv is not a Windows environment.")

        # .venv is generated tooling, not application data.
        # This also handles a Linux .venv copied inside the project ZIP.
        print("[INFO] Recreating only the generated .venv directory...")
        shutil.rmtree(VENV_DIR)

    command, version = find_python()
    if not command:
        raise RuntimeError(
            "Python 3.11, 3.12 or 3.13 was not found.\n"
            "Install Python 3.13 and enable the Python Launcher, then run:\n"
            "py -3.13 setup_windows.py"
        )

    print("[OK] Selected Python command:", " ".join(command))
    print("[OK] Python version:", f"{version[0]}.{version[1]}")
    print("[INFO] Creating Windows virtual environment...")

    run_command([*command, "-m", "venv", str(VENV_DIR)])

    if not VENV_PYTHON.exists():
        raise RuntimeError("Could not create .venv\\Scripts\\python.exe.")

    print("[OK] Windows virtual environment created.")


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
        raise RuntimeError("Missing .env.example.")

    lines = ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()

    update_env_value(lines, "ADMIN_USERNAME", "admin")
    update_env_value(lines, "ADMIN_PASSWORD", secrets.token_urlsafe(18))
    update_env_value(lines, "APP_SECRET", secrets.token_urlsafe(48))
    update_env_value(lines, "DEVICE_TOKEN", secrets.token_urlsafe(32))
    update_env_value(lines, "DEMO_MODE", "false")

    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")

    try:
        ENV_FILE.chmod(0o600)
    except OSError:
        pass

    config = {
        line.split("=", 1)[0]: line.split("=", 1)[1]
        for line in lines
        if "=" in line and not line.lstrip().startswith("#")
    }

    print("[OK] Created .env")
    print()
    print("ADMIN LOGIN INFORMATION")
    print("-----------------------")
    print("Username:", config.get("ADMIN_USERNAME", "admin"))
    print("Password:", config.get("ADMIN_PASSWORD", "(not available)"))
    print("Save the password before closing this window.")
    print("Device token is stored in .env. Do not upload .env to GitHub.")


def main():
    print_title("ATTENDA - WINDOWS 11 SETUP")
    print("Project:", ROOT)

    print_title("STEP 1 - CHECK PROJECT FILES")
    required_files = [
        BACKEND_REQUIREMENTS,
        PACKAGE_LOCK,
        ENV_EXAMPLE,
        ROOT / "database" / "setup.py",
        ROOT / "database" / "schema.sql",
    ]

    for file_path in required_files:
        if not file_path.exists():
            raise RuntimeError(f"Missing required file: {file_path}")
        print("[OK]", file_path.relative_to(ROOT))

    print_title("STEP 2 - CHECK NODE.JS")
    check_node()

    print_title("STEP 3 - CREATE PYTHON ENVIRONMENT")
    create_virtual_environment()

    print_title("STEP 4 - CONFIGURE ENVIRONMENT")
    create_environment_file()

    print_title("STEP 5 - INSTALL BACKEND DEPENDENCIES")
    run_command([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip"])
    run_command([
        str(VENV_PYTHON),
        "-m",
        "pip",
        "install",
        "-r",
        str(BACKEND_REQUIREMENTS),
    ])
    print("[OK] Backend dependencies installed.")

    print_title("STEP 6 - INITIALIZE SQLITE")
    run_command([
        str(VENV_PYTHON),
        "-m",
        "database.setup",
        "--empty",
    ])
    print("[OK] SQLite initialized/upgraded.")
    print("No demo students or attendance records were inserted.")

    print_title("STEP 7 - INSTALL FRONTEND DEPENDENCIES")
    run_command(["npm", "ci", "--no-audit", "--no-fund"], cwd=FRONTEND_DIR)
    print("[OK] Frontend dependencies installed.")

    print_title("STEP 8 - BUILD FRONTEND")
    run_command(["npm", "run", "build"], cwd=FRONTEND_DIR)

    dist_index = FRONTEND_DIR / "dist" / "index.html"
    if not dist_index.exists():
        raise RuntimeError("Frontend build completed but frontend/dist/index.html is missing.")

    print("[OK] React frontend built.")

    print_title("SETUP COMPLETED")
    print("Python environment:", VENV_DIR)
    print("Database:", ROOT / "database" / "attendance.db")
    print()
    print("Next step:")
    print("  .venv\\Scripts\\python.exe main_windows.py")
    print()
    print("Existing .env and SQLite records were preserved.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print_title("SETUP FAILED")
        print("Command failed:", error.cmd)
        print("Exit code:", error.returncode)
        print("Send the complete error log for diagnosis.")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n[INFO] Setup cancelled.")
        sys.exit(130)
    except Exception as error:
        print_title("SETUP FAILED")
        print(error)
        sys.exit(1)
