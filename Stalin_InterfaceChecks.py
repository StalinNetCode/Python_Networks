#!/usr/bin/env python3
import pexpect
import re
import sys
import json
from dataclasses import dataclass

SSH_OPTS = "-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10"

@dataclass
class Report:
    device: str
    os: str
    interface: str
    admin_status: str = "unknown"
    oper_status: str = "unknown"
    up_time: str = "unknown"
    last_flap: str = "unknown"
    protocols: list = None
    ospf_cost: str = "n/a"

def ssh_spawn(host, user, password):
    child = pexpect.spawn(f"ssh {SSH_OPTS} {user}@{host}", encoding="utf-8", timeout=20)
    i = child.expect([r"[Pp]assword:", r"yes/no", r">", r"#"])
    if i == 0:
        child.sendline(password)
    elif i == 1:
        child.sendline("yes")
        child.expect("[Pp]assword:")
        child.sendline(password)
    # land on a prompt
    child.expect([r"\n.*#\s*$", r"\n.*>\s*$"])
    return child

def detect_os(child):
    # Try a generic "show version"
    child.sendline("show version | no-more")
    child.expect([r"\n.*#\s*$", r"\n.*>\s*$"])
    output = child.before
    if "JUNOS" in output or re.search(r"Junos:\s", output):
        return "junos"
    if "TiMOS" in output or "Nokia" in output or "SR OS" in output:
        return "sros"
    # Fallback: try SR OS router context
    child.sendline("show router | no-more")
    child.expect([r"\n.*#\s*$", r"\n.*>\s*$"])
    if "Router" in child.before and "Routes" in child.before:
        return "sros"
    return "unknown"

def run_cmd(child, cmd):
    child.sendline(cmd)
    child.expect([r"\n.*#\s*$", r"\n.*>\s*$"])
    return child.before

def get_prompt_mode(child):
    # Returns '#' (config/enable) or '>' (oper)
    m = re.search(r"([>#])\s*$", child.after or "")
    return m.group(1) if m else ">"

def ensure_op_mode(child):
    # For Junos: 'cli' ensures we're at CLI; 'show' works in op mode anyway
    child.sendline("cli")
    child.expect([r"\n.*>\s*$", r"\n.*#\s*$"])

# ---------- JUNOS parsers ----------

def junos_interface_basic(child, intf):
    # terse interface for status + IP
    out = run_cmd(child, f"show interfaces {intf} terse | no-more")
    # admin/oper
    admin = "unknown"
    oper = "unknown"
    ip_primary = None
    for line in out.splitlines():
        # ge-0/0/0                up    up
        m = re.match(rf"^{re.escape(intf)}\s+(\S+)\s+(\S+)", line.strip())
        if m:
            admin, oper = m.group(1), m.group(2)
        # ge-0/0/0.0              up    up      10.0.0.1/31
        m2 = re.match(rf"^{re.escape(intf)}\.\d+\s+\S+\s+\S+\s+(\S+)", line.strip())
        if m2 and "/" in m2.group(1):
            ip_primary = m2.group(1).split("/")[0]
    # detail for flap/uptime
    out_d = run_cmd(child, f"show interfaces {intf} extensive | no-more")
    # Last flap
    flap = "unknown"
    m = re.search(r"Last flapped:\s*(.+)", out_d)
    if m:
        flap = m.group(1).strip()
    # Uptime (Input/Output rate doesn’t give pure uptime; use "Physical link is Up for")
    up = "unknown"
    m2 = re.search(r"Physical link is Up for\s+([^\n]+)", out_d)
    if m2:
        up = m2.group(1).strip()
    return admin, oper, up, flap, ip_primary

def junos_ospf_on_interface(child, intf):
    # Check OSPF interface detail
    out = run_cmd(child, f"show ospf interface {intf} detail | no-more")
    if "OSPF Interface" in out or re.search(r"^( *Address Family:)|Designated Router", out, re.M):
        # Try to extract cost
        cost = "unknown"
        m = re.search(r"Cost:\s*(\d+)", out)
        if m:
            cost = m.group(1)
        return True, cost
    # Also check config if needed:
    out_cfg = run_cmd(child, "show configuration protocols ospf | display set | no-more")
    if re.search(rf"\binterface {re.escape(intf)}\b", out_cfg):
        # Try to find metric under that stanza (best effort)
        m = re.search(rf"set protocols ospf .+ interface {re.escape(intf)} .*?metric (\d+)", out_cfg)
        return True, m.group(1) if m else "unknown"
    return False, "n/a"

def junos_bgp_on_interface(child, intf_ip):
    if not intf_ip:
        return False
    out = run_cmd(child, "show bgp neighbor | no-more")
    # Look for "Local address: x.x.x.x" under any neighbor
    # If local address matches interface IP, infer BGP tied to that interface
    blocks = out.split("Peer: ")
    for b in blocks:
        if "Local address:" in b:
            m = re.search(r"Local address:\s*([0-9.]+)", b)
            if m and m.group(1) == intf_ip:
                return True
    return False

# ---------- SR OS parsers ----------

def sros_interface_basic(child, intf):
    # base router context
    run_cmd(child, "environment no more")
    out = run_cmd(child, f"show router interface {intf}")
    admin = "unknown"
    oper = "unknown"
    ip_primary = None
    # Example lines:
    # Admin state : up   Oper state : up
    m = re.search(r"Admin state\s*:\s*(\S+).+Oper state\s*:\s*(\S+)", out, re.S)
    if m:
        admin, oper = m.group(1).lower(), m.group(2).lower()
    # Primary IP
    m2 = re.search(r"Primary IP address\s*:\s*([0-9.]+)", out)
    if m2:
        ip_primary = m2.group(1)
    # Uptime & Last flap
    out_port = run_cmd(child, f"show port {intf}")
    up = "unknown"
    flap = "unknown"
    # Uptime often as "Operational state duration :" or "Up time :"
    m3 = re.search(r"(Up time|Operational state duration)\s*:\s*([^\n]+)", out_port)
    if m3:
        up = m3.group(2).strip()
    m4 = re.search(r"(Last state change|Last flap)\s*:\s*([^\n]+)", out_port)
    if m4:
        flap = m4.group(2).strip()
    return admin, oper, up, flap, ip_primary

def sros_ospf_on_interface(child, intf):
    out = run_cmd(child, f"show router ospf interface {intf} detail")
    if "OSPF Interface" in out or "Area" in out:
        # Try to parse cost
        m = re.search(r"Cost\s*:\s*(\d+)", out)
        cost = m.group(1) if m else "unknown"
        return True, cost
    # Fallback: check config display
    out_cfg = run_cmd(child, "show router ospf interface")
    if re.search(rf"\b{re.escape(intf)}\b", out_cfg):
        return True, "unknown"
    return False, "n/a"

def sros_bgp_on_interface(child, intf_ip):
    if not intf_ip:
        return False
    out = run_cmd(child, "show router bgp neighbor")
    # Look for Local Address
    # Neighbor ... Local Addr : X.X.X.X
    for line in out.splitlines():
        m = re.search(r"Local (Addr|Address)\s*:\s*([0-9.]+)", line)
        if m and m.group(2) == intf_ip:
            return True
    return False

def make_report(host, user, password, interface):
    rep = Report(device=host, os="unknown", interface=interface, protocols=[])
    child = ssh_spawn(host, user, password)
    ensure_op_mode(child)
    os_type = detect_os(child)
    rep.os = os_type

    if os_type == "junos":
        admin, oper, up, flap, ip = junos_interface_basic(child, interface)
        rep.admin_status, rep.oper_status, rep.up_time, rep.last_flap = admin, oper, up, flap
        ospf_present, ospf_cost = junos_ospf_on_interface(child, interface)
        if ospf_present:
            rep.protocols.append("OSPF")
            rep.ospf_cost = ospf_cost
        if junos_bgp_on_interface(child, ip):
            rep.protocols.append("BGP")

    elif os_type == "sros":
        admin, oper, up, flap, ip = sros_interface_basic(child, interface)
        rep.admin_status, rep.oper_status, rep.up_time, rep.last_flap = admin, oper, up, flap
        ospf_present, ospf_cost = sros_ospf_on_interface(child, interface)
        if ospf_present:
            rep.protocols.append("OSPF")
            rep.ospf_cost = ospf_cost
        if sros_bgp_on_interface(child, ip):
            rep.protocols.append("BGP")
    else:
        rep.admin_status = rep.oper_status = rep.up_time = rep.last_flap = "unknown"

    try:
        child.sendline("exit")
        child.close()
    except Exception:
        pass
    return rep

def main():
    if len(sys.argv) < 5:
        print(f"Usage: {sys.argv[0]} <host> <username> <password> <interface>")
        sys.exit(1)
    host, user, password, interface = sys.argv[1:5]
    rep = make_report(host, user, password, interface)
    # Pretty print
    print("\n=== Interface Report ===")
    print(f"Device         : {rep.device}")
    print(f"OS             : {rep.os}")
    print(f"Interface      : {rep.interface}")
    print(f"Admin Status   : {rep.admin_status}")
    print(f"Oper Status    : {rep.oper_status}")
    print(f"Up Time        : {rep.up_time}")
    print(f"Last Flap      : {rep.last_flap}")
    print(f"Protocols      : {', '.join(rep.protocols) if rep.protocols else 'None detected'}")
    print(f"OSPF Cost      : {rep.ospf_cost}")

if __name__ == "__main__":
    main()
