
import scapy.all as scapy
from concurrent.futures import ThreadPoolExecutor, as_completed
from socket import gethostbyaddr
import socket
import subprocess
import platform

from misc import (
    NetworkInterface,
    get_vendor_from_mac_add,
    get_usable_hosts,
    get_network_interfaces
)


class Host:

    def __init__(self, ip, mac):
        self.ip = ip
        self.mac = mac
        self.vendor = get_vendor_from_mac_add(mac)
        self.hostname = "Unknown"

    def resolve_hostname(self):
        try:
            self.hostname = gethostbyaddr(self.ip)[0]
        except (socket.herror, socket.gaierror, OSError):
            pass


class NetScanner:

    def __init__(
        self,
        interface: NetworkInterface,
        timeout: float = 2,
        THREADS: int = 10
    ):
        self.interface = interface
        self._timeout = timeout
        self._THREADS = THREADS
        self._last_discovered_hosts = {}
        self._usable_host = get_usable_hosts(self.interface)


    # Scanning helper functions
    def ping(self, host, isWindows=platform.system().lower() == "windows"):
        param = "-n" if isWindows else "-c"

        command = ["ping", param, "2", host]

        try:
            result = subprocess.run(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3
            )

            return result.returncode == 0

        except subprocess.TimeoutExpired:
            return False

    def get_mac(self, ip):
        arp = scapy.ARP(pdst=ip)
        ether = scapy.Ether(dst="ff:ff:ff:ff:ff:ff")

        packet = ether / arp

        result = scapy.srp(packet, timeout=2, verbose=False)[0]

        for sent, received in result:
            return received.hwsrc

        return None

    def _resolve_hostnames(self):
        print("[*] Resolving hostnames...")

        with ThreadPoolExecutor(
            max_workers=self._THREADS
        ) as executor:

            futures = [
                executor.submit(host.resolve_hostname)
                for host in self._last_discovered_hosts.values()
            ]

            for future in as_completed(futures):
                future.result()

    # Main user functions
    def pingSweep(self, update = False):
        isWindows = platform.system().lower() == "windows"
        if not update:
            self._last_discovered_hosts = {}
        for host in self._usable_host:
            isUp = self.ping(host, isWindows=isWindows)
            if isUp:
                if not self._last_discovered_hosts[host]: # Update only if it doesnt exist
                    self._last_discovered_hosts[host] = Host(
                                                            ip=host,
                                                            mac=self.get_mac(host)
                                                        )
                self._print_last_hosts_table()
        self._resolve_hostnames()


    def scan(self, hosts, update=False):
        arp_request = scapy.ARP(pdst=hosts)

        broadcast = scapy.Ether(
            dst="ff:ff:ff:ff:ff:ff"
        )

        packet = broadcast / arp_request

        answered, unanswered = scapy.srp(
            packet,
            iface=self.interface.name,
            timeout=self._timeout,
            retry=3,
            inter=0.05,
            verbose=False
        )

        if not update:
            self._last_discovered_hosts = {}

        for sent, received in answered:
            host = Host(
                received.psrc,
                received.hwsrc
            )
            self._last_discovered_hosts[host.ip] = host

        self._resolve_hostnames()


    # Scanner class functions

    def get_last_hosts(self):
        return self._last_discovered_hosts

    def _print_last_hosts_table(self):
        from rich.console import Console
        from rich.table import Table

        table = Table(
            title="Hosts Found",
            show_lines=True
        )

        table.add_column("#")
        table.add_column("IP Address")
        table.add_column("MAC Address")
        table.add_column("Hostname")
        table.add_column("Vendor")

        for num, host in enumerate(
            self._last_discovered_hosts.values(),
            start=1
        ):

            table.add_row(
                str(num),
                host.ip,
                host.mac,
                host.hostname,
                host.vendor
            )

        Console().print(table)


if __name__ == "__main__":

    import sys

    try:
        selected = next(
            (
                interface
                for interface in get_network_interfaces()
                if interface.name == "en0"
            ),
            None
        )

        if not selected:
            sys.exit("Interface en0 not found")

        scanner = NetScanner(selected)

        hosts = get_usable_hosts(selected)

        print("[*] Scanning network...")

        scanner.scan(hosts)
        scanner._print_last_hosts_table()

        print("[*] Refreshing with an arp scan the network results...")
        scanner.scan(hosts, update=True)
        scanner._print_last_hosts_table()

        print("[*] Doing a ping sweep that updates the results...")
        scanner.pingSweep(update=True)
        scanner._print_last_hosts_table()

        print("[*] Doing a ping sweep with cleared hosts...")
        scanner.pingSweep()
        scanner._print_last_hosts_table()

        print("[*] Doing a ping sweep that updates the results...")
        scanner.pingSweep(update=True)
        scanner._print_last_hosts_table()

    except KeyboardInterrupt:
        print("\nScan interrupted.")
