"""Pure rule check shared by local operator verification; no AWS calls."""
def public_ssh(permissions):
    for rule in permissions:
        protocol = str(rule.get("IpProtocol"))
        exposed = protocol == "-1" or (protocol in ("tcp", "6") and rule.get("FromPort", 65536) <= 22 <= rule.get("ToPort", -1))
        if exposed and (any(x.get("CidrIp") == "0.0.0.0/0" for x in rule.get("IpRanges", [])) or
                        any(x.get("CidrIpv6") == "::/0" for x in rule.get("Ipv6Ranges", []))):
            return True
    return False
