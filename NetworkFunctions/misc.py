import ipaddress
import requests
import ifaddr
import json
import os
from dotenv import load_dotenv
from pathlib import Path
import time


class NetworkInterface:
    def __init__(self, name, description, ip_address, subnet_mask):
        self.name = name
        self.description = description
        self.ip_address = ip_address
        self.subnet_mask = subnet_mask
        

def get_network_interfaces():
    network_interfaces = []

    adapters = ifaddr.get_adapters()

    for adapter in adapters:
        for ip in adapter.ips:
            
            # Skip IPv6 addresses
            if not isinstance(ip.ip, str):
                continue
            
            ip_address = ip.ip
            subnet_mask = ip.network_prefix

            interface = NetworkInterface(
                adapter.name,
                adapter.nice_name,
                ip_address,
                subnet_mask
            )

            network_interfaces.append(interface)

    return network_interfaces


def get_usable_hosts(interface: NetworkInterface):

    address = ipaddress.ip_address(interface.ip_address)

    if address.version != 4:
        raise ValueError("Only IPv4 interfaces are supported")

    network = ipaddress.ip_network(
        f"{address}/{interface.subnet_mask}",
        strict=False
    )

    return [str(host) for host in network.hosts()]


# Function to make an API request and return a device's manufacturer by MAC address
def get_vendor_from_mac_add(mac_address: str) -> str:
    time.sleep(0.5) # Limiter for requests per second
    dotenv_path = Path('../.env')
    load_dotenv(dotenv_path=dotenv_path)
    api_key = os.getenv('MAC_VENDOR_API')

    url = f"https://api.macvendors.com/v1/lookup/{mac_address}"
    headers = {f"Authorization": f"Bearer {api_key}"}
    api = requests.get(url=url, headers=headers)
    if "errors" in api.json():
        return "Unknown"
    else:
        return api.json()["data"]["organization_name"]

if __name__ == "__main__":
    net_interfaces = get_network_interfaces()
    interface = NetworkInterface(
        "en0",
        "Wi-Fi",
        "192.168.1.25",
        24
    )

    for ip in get_usable_hosts(interface):
        print(ip)

def load_ports(protocol):
    path = os.path.join("ports", f"{protocol}_ports.json")

    with open(path, "r") as file:
        data = json.load(file)

    return {int(port): service for port, service in data.items()}


