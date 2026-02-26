import os
import shutil
import subprocess

import yaml
from dotenv import dotenv_values

# =============================================================================
# CONFIGURATION - Edit these values for your project
# =============================================================================

# Required - App identity
APP_NAME = "python-csv-exporter"  # CloudFoundry app name

# Required - Python version (must match CF buildpack supported versions)
# See: https://github.com/cloudfoundry/python-buildpack/releases
PYTHON_VERSION = "3.12.10"

# Required - Start command
START_COMMAND = "python start.py"

# Resources
MEMORY = "256M"  # e.g., "256M", "512M", "1G", "2G"
DISK_QUOTA = "512M"  # e.g., "1G", "2G", "4G"
INSTANCES = 1  # Number of instances (use 1 for apps with local file storage)

# Buildpacks (list)
BUILDPACKS = ["python_buildpack"]

# Health check (set to None to use CF defaults)
HEALTH_CHECK_TYPE = None  # "http", "port", or "process"
HEALTH_CHECK_ENDPOINT = None  # e.g., "/health" (only used if type is "http")

# Routing (set to None to use CF defaults)
RANDOM_ROUTE = None  # True for random route, False for route based on app name

# Environment variables to exclude from .env when pushing
ENV_VARS_TO_EXCLUDE = ["PORT", "ENV", "LOG_LEVEL"]

# =============================================================================
# END OF CONFIGURATION - No need to edit below this line
# =============================================================================


def validate_config():
    """Ensure required configuration values are set."""
    required = {
        "APP_NAME": APP_NAME,
        "PYTHON_VERSION": PYTHON_VERSION,
        "START_COMMAND": START_COMMAND,
    }
    missing = [k for k, v in required.items() if not v]
    if missing:
        print(f"❌ Missing required configuration: {', '.join(missing)}")
        print("   Please edit the CONFIGURATION section at the top of this file.")
        exit(1)
    print("✅ Configuration validated")


def generate_requirements():
    """Generate requirements.txt from pyproject.toml using uv."""
    try:
        subprocess.run(
            [
                "uv",
                "export",
                "--format",
                "requirements-txt",
                "--no-dev",
                "-o",
                "requirements.txt",
            ],
            check=True,
        )
        print("✅ requirements.txt generated from pyproject.toml")
    except FileNotFoundError:
        if os.path.exists("requirements.txt"):
            print("⚠️  uv not found, using existing requirements.txt")
        else:
            print("⚠️  uv not found and no requirements.txt exists")
            print("   Please install uv or create requirements.txt manually")
    except subprocess.CalledProcessError as e:
        if os.path.exists("requirements.txt"):
            print(f"⚠️  uv export failed: {e}")
            print("   Using existing requirements.txt")
        else:
            print(f"⚠️  uv export failed: {e}")
            print("   No existing requirements.txt found")


def cleanup_generated_files():
    """Remove generated files after successful push."""
    files_to_remove = ["manifest.yml", "runtime.txt", ".cfignore", "requirements.txt"]

    for file in files_to_remove:
        try:
            if os.path.exists(file):
                os.remove(file)
                print(f"🧹 Removed {file}")
        except Exception as e:
            print(f"⚠️  Warning: Could not remove {file}: {e}")


def generate_cfignore():
    """Generate .cfignore file to exclude unnecessary files from CF push."""
    cfignore_content = """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual environments
venv/
ENV/
env/
.venv/

# IDEs
.vscode/
.idea/
*.swp
*.swo
*~

# Testing
.pytest_cache/
.coverage
htmlcov/
.tox/

# Environment files (if you don't want to upload them)
.env
.env.local

# Git
.git/
.gitignore

# Documentation
docs/
*.md

# CI/CD
.github/
.gitlab-ci.yml

# Logs
*.log
logs/

# OS
.DS_Store
Thumbs.db

# Other
node_modules/
*.tmp
*.bak
scripts/

# Media 
*.png
"""

    with open(".cfignore", "w") as f:
        f.write(cfignore_content)

    print("✅ .cfignore written to disk")


def build_manifest():
    """Build the CloudFoundry manifest dictionary."""
    # Load .env into a dict and convert to regular dict
    env_vars = dict(dotenv_values(".env"))

    # Remove excluded environment variables
    for var in ENV_VARS_TO_EXCLUDE:
        env_vars.pop(var, None)

    # Build application config
    app_config = {
        "name": APP_NAME,
        "path": "./",
        "memory": MEMORY,
        "disk_quota": DISK_QUOTA,
        "instances": INSTANCES,
        "buildpacks": BUILDPACKS,
        "command": START_COMMAND,
    }

    # Add environment variables if any exist
    if env_vars:
        app_config["env"] = env_vars

    # Add optional health check config
    if HEALTH_CHECK_TYPE:
        app_config["health-check-type"] = HEALTH_CHECK_TYPE
        if HEALTH_CHECK_TYPE == "http" and HEALTH_CHECK_ENDPOINT:
            app_config["health-check-http-endpoint"] = HEALTH_CHECK_ENDPOINT

    # Add optional routing config
    if RANDOM_ROUTE is not None:
        app_config["random-route"] = RANDOM_ROUTE

    return {"applications": [app_config]}


def main():
    # Validate configuration first
    validate_config()

    # Generate requirements.txt from pyproject.toml
    generate_requirements()

    # Build manifest
    manifest = build_manifest()

    # Convert dict → YAML with clean formatting
    manifest_yaml_body = yaml.dump(
        manifest, sort_keys=False, default_flow_style=False, indent=2
    )

    # Add top-of-file dashes
    manifest_yaml = "---\n" + manifest_yaml_body

    # Print manifest to console for confirmation
    print("Generated manifest.yml:\n" + manifest_yaml)

    # Write manifest.yml
    with open("manifest.yml", "w") as f:
        f.write(manifest_yaml)

    print("✅ manifest.yml written to disk")

    # Generate runtime.txt with Python version
    with open("runtime.txt", "w") as f:
        f.write(PYTHON_VERSION + "\n")

    print(f"✅ runtime.txt written with version: {PYTHON_VERSION}")

    # Generate .cfignore file
    generate_cfignore()

    # Determine which CF CLI to use
    cf_command = None

    # Check for cf8 first, then cf
    if shutil.which("cf8"):
        cf_command = "cf8"
        print("🔍 Using cf8 CLI")
    elif shutil.which("cf"):
        cf_command = "cf"
        print("🔍 Using cf CLI")
    else:
        print("❌ Neither cf8 nor cf CLI found in PATH")
        exit(1)

    # Push with the available CF CLI
    try:
        subprocess.run([cf_command, "push"], check=True)
        print(f"✅ Successfully pushed using {cf_command}")
    except subprocess.CalledProcessError as e:
        print(f"❌ Cloud Foundry push failed with {cf_command}: {e}")
        exit(1)

    # Clean up generated files after successful push
    cleanup_generated_files()
    print("✅ Cleanup complete")


if __name__ == "__main__":
    main()
