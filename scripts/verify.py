"""Verify the OSPF network against inventory.yaml.

For every router it checks:
  1. hostname matches the inventory
  2. the OSPF neighbors in state Full are exactly the routers that share a link
     with it (compared by router ID, not just counted)
  3. there is an OSPF route to the loopback and the LAN of the two other routers

OSPF needs up to ~40 s to converge, so the checks are retried until they all
pass or the time runs out. Prints RESULT: PASS (exit 0) or RESULT: FAIL (exit 1).
With --save, the config is saved on all routers, only when the result is PASS.

Usage:
  python verify.py [--save] [--inventory FILE] [--timeout SEC] [--interval SEC]
"""
import argparse
import os
import re
import sys
import time

from netmiko import ConnectHandler

from devices import connection, load_routers

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# Expected state, computed only from the inventory (no hard-coded addresses)
# ---------------------------------------------------------------------------
def build_expectations(routers):
    """Return {name: {"hostname", "neighbors": set(router IDs), "routes": {prefix: label}}}.

    A network that appears on two routers is a link: those routers are OSPF
    neighbors. A network that appears on only one router is that router's LAN.
    """
    owners = {}  # network -> list of router names that have it
    for name, info in routers.items():
        for itf in info["interfaces"]:
            owners.setdefault(itf["network"], []).append(name)

    lans = {}  # router name -> list of LAN networks
    for network, names in owners.items():
        if len(names) == 1:
            lans.setdefault(names[0], []).append(network)

    expected = {}
    for name, info in routers.items():
        neighbors = set()
        for itf in info["interfaces"]:
            for other in owners[itf["network"]]:
                if other != name:
                    neighbors.add(routers[other]["router_id"])

        routes = {}
        for other, other_info in routers.items():
            if other == name:
                continue
            routes[other_info["loopback"]] = f"loopback {other}"
            for lan in lans.get(other, []):
                routes[lan] = f"LAN {other}"

        expected[name] = {
            "hostname": info["hostname"],
            "neighbors": neighbors,
            "routes": routes,
        }
    return expected


# ---------------------------------------------------------------------------
# Parsers for FRR (vtysh) output
# ---------------------------------------------------------------------------
def parse_hostname(running_config):
    m = re.search(r"^hostname\s+(\S+)", running_config, re.MULTILINE)
    return m.group(1) if m else None


def parse_full_neighbors(ospf_neighbor):
    """Router IDs of neighbors whose state starts with 'Full'."""
    full = set()
    for line in ospf_neighbor.splitlines():
        cols = line.split()
        if len(cols) >= 3 and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", cols[0]):
            if cols[2].startswith("Full"):
                full.add(cols[0])
    return full


def parse_ospf_routes(route_ospf):
    """Prefixes of OSPF routes that are selected and installed (O>*)."""
    return set(re.findall(r"^O>\*\s+(\S+)", route_ospf, re.MULTILINE))


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
def check_router(conn, exp):
    """Run the checks on one router. Return a list of (ok, message)."""
    results = []

    hostname = parse_hostname(conn.send_command("show running-config"))
    results.append((
        hostname == exp["hostname"],
        f"hostname {hostname} (expected {exp['hostname']})",
    ))

    full = parse_full_neighbors(conn.send_command("show ip ospf neighbor"))
    want = exp["neighbors"]
    msg = f"OSPF Full neighbors {sorted(full)} (expected {sorted(want)})"
    if full != want:
        missing, extra = want - full, full - want
        if missing:
            msg += f", missing {sorted(missing)}"
        if extra:
            msg += f", unexpected {sorted(extra)}"
    results.append((full == want, msg))

    routes = parse_ospf_routes(conn.send_command("show ip route ospf"))
    for prefix, label in exp["routes"].items():
        ok = prefix in routes
        results.append((ok, f"OSPF route to {label} {prefix}" + ("" if ok else " not found")))

    return results


def run_checks(routers, expected, conns):
    """One round of checks on all routers. Return (all_ok, lines)."""
    all_ok = True
    lines = []
    for name, info in routers.items():
        try:
            if name not in conns:
                conns[name] = ConnectHandler(**connection(host_info(info)))
            results = check_router(conns[name], expected[name])
        except Exception as e:  # SSH down, router restarting, ...
            conns.pop(name, None)
            results = [(False, f"cannot connect to {info['hostname']}: {e.__class__.__name__}: {e}")]
        for ok, msg in results:
            all_ok &= ok
            lines.append(f"[{'PASS' if ok else 'FAIL'}] {name}: {msg}")
    return all_ok, lines


def host_info(info):
    """devices.connection() reads 'host'; the inventory calls it 'management_ip'."""
    return {**info, "host": info.get("host") or info["management_ip"]}


def save_all(routers, conns):
    """Save the running config on every router. Return True if all succeeded."""
    ok_all = True
    for name, info in routers.items():
        try:
            if name not in conns:
                conns[name] = ConnectHandler(**connection(host_info(info)))
            out = conns[name].send_command("write memory")
            ok = "[OK]" in out and not any(l.startswith("%") for l in out.splitlines())
        except Exception as e:
            ok, out = False, f"{e.__class__.__name__}: {e}"
        ok_all &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: save config" + ("" if ok else f" -> {out.strip()}"))
    return ok_all


def main():
    parser = argparse.ArgumentParser(description="Verify OSPF state against the inventory")
    parser.add_argument("--save", action="store_true", help="save config on all routers if RESULT is PASS")
    parser.add_argument("--inventory", default=os.path.join(HERE, "inventory.yaml"))
    parser.add_argument("--timeout", type=int, default=90, help="seconds to keep retrying (default 90)")
    parser.add_argument("--interval", type=int, default=10, help="seconds between retries (default 10)")
    args = parser.parse_args()

    routers = load_routers(args.inventory)
    expected = build_expectations(routers)
    conns = {}

    deadline = time.monotonic() + args.timeout
    attempt = 0
    try:
        while True:
            attempt += 1
            ok, lines = run_checks(routers, expected, conns)
            if ok or time.monotonic() + args.interval > deadline:
                break
            failed = sum(l.startswith("[FAIL]") for l in lines)
            print(f"attempt {attempt}: {failed} check(s) failed, retrying in {args.interval}s ...")
            time.sleep(args.interval)

        print(f"--- attempt {attempt} ---")
        print("\n".join(lines))
        print(f"RESULT: {'PASS' if ok else 'FAIL'}")

        if args.save:
            if ok:
                if not save_all(routers, conns):
                    print("save failed on at least one router")
                    return 1
            else:
                print("--save skipped: RESULT is FAIL, config not saved")
        return 0 if ok else 1
    finally:
        for c in conns.values():
            try:
                c.disconnect()
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
