"""Backup running-config of all routers defined in inventory.yaml."""
from datetime import datetime
from pathlib import Path
import sys

from netmiko import ConnectHandler

from devices import connection, load_routers

BASE_DIR = Path(__file__).resolve().parent
INVENTORY_PATH = BASE_DIR / "inventory.yaml"
BACKUP_DIR = BASE_DIR / "backups"


def backup_router(name, info, timestamp):
    """Connect to one router via SSH and save 'show running-config' to a .cfg file."""
    hostname = info.get("hostname", name)
    conn_info = {**info, "host": info.get("host") or info["management_ip"]}
    params = connection(conn_info)

    with ConnectHandler(**params) as conn:
        config = conn.send_command("show running-config")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup_path = BACKUP_DIR / f"{hostname}-{timestamp}.cfg"
    backup_path.write_text(config.rstrip() + "\n", encoding="utf-8")
    return backup_path


def main():
    """Back up all routers in inventory.yaml into scripts/backups/."""
    routers = load_routers(str(INVENTORY_PATH))
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    failed = False

    for name, info in routers.items():
        hostname = info.get("hostname", name)
        try:
            backup_path = backup_router(name, info, timestamp)
            print(f"[OK] {hostname} -> {backup_path}")
        except Exception as exc:
            print(f"[FAIL] {hostname}: {exc}", file=sys.stderr)
            failed = True

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
