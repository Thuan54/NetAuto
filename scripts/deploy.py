"""Render and deploy FRRouting configuration to all inventory routers."""

import argparse
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from devices import connection, load_routers


SCRIPT_DIR = Path(__file__).resolve().parent
INVENTORY = SCRIPT_DIR / "inventory.yaml"
TEMPLATE_DIR = SCRIPT_DIR / "templates"


def render_config(router):
    """Render the router configuration from the Jinja2 template."""
    environment = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    template = environment.get_template("router.j2")
    return template.render(router=router)


def deploy(router_name, router, config):
    """Apply rendered configuration to one router over SSH."""
    try:
        from netmiko import ConnectHandler
        from netmiko.exceptions import (
            NetmikoAuthenticationException,
            NetmikoTimeoutException,
        )
    except ModuleNotFoundError as error:
        raise SystemExit(
            "Netmiko is required for deployment; install netauto/requirements.txt"
        ) from error

    print(f"Deploying {router_name} ({router['management_ip']})...")
    try:
        with ConnectHandler(**connection(router)) as ssh:
            commands = [line for line in config.splitlines() if line.strip()]
            output = ssh.send_config_set(commands)
    except (
        NetmikoAuthenticationException,
        NetmikoTimeoutException,
        EOFError,
        OSError,
    ) as error:
        raise SystemExit(f"Failed to deploy {router_name}: {error}") from error

    error_lines = [
        line
        for line in output.splitlines()
        if line.lstrip().startswith("%")
    ]
    if error_lines:
        for line in error_lines:
            print(f"[FAIL] {line}")
        raise SystemExit(1)

    print(f"Deployed {router_name}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Render and deploy FRRouting configuration"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="render configuration without connecting to routers",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    routers = load_routers(INVENTORY)

    for router_name, router in routers.items():
        config = render_config(router)
        if args.dry_run:
            print(f"\n===== {router_name} =====")
            print(config, end="")
            continue

        deploy(router_name, router, config)


if __name__ == "__main__":
    main()