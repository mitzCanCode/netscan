
import scapy.all as scapy
from concurrent.futures import ThreadPoolExecutor, as_completed
from socket import gethostbyaddr
import socket
import subprocess
import platform
import errno

from misc import (
    NetworkInterface,
    get_vendor_from_mac_add,
    get_usable_hosts,
    get_network_interfaces,
    load_ports
)

class Port:
    def __init__(self, port_number, service, status):
        self.port_number = port_number
        self.service = service
        self.status = status

    def __repr__(self):
        return (
            f"Port({self.port_number}, "
            f"{self.service}, {self.status})"
        )

class Host:

    def __init__(self, ip, mac):
        self.ip = ip
        self.mac = mac
        
        self.vendor = get_vendor_from_mac_add(mac) if mac else "Unknown"
        self.hostname = "Unknown"
        self._last_discovered_udp = []
        self._last_discovered_tcp = []

    def resolve_hostname(self):
        try:
            self.hostname = gethostbyaddr(self.ip)[0]
        except (socket.herror, socket.gaierror, OSError):
            pass
    
    def get_tcp_ports(self):
        return self._last_discovered_tcp.copy()

    def get_udp_ports(self):
        return self._last_discovered_udp.copy()
    
    
    def _print_last_host_ports(self):
        from rich.console import Console
        from rich.table import Table

        console = Console()

        table = Table(
            title=f"Open Ports - {self.ip}",
            show_lines=True
        )

        table.add_column("Protocol")
        table.add_column("Port", justify="right")
        table.add_column("Service")
        table.add_column("Status")

        open_ports = [
            ("TCP", port)
            for port in self._last_discovered_tcp
            if port.status == "OPEN"
        ] + [
            ("UDP", port)
            for port in self._last_discovered_udp
            if port.status == "OPEN"
        ]

        if not open_ports:
            console.print(f"[yellow]No confirmed open ports found on {self.ip}.[/yellow]")
            return

        for protocol, port in open_ports:
            table.add_row(
                protocol,
                str(port.port_number),
                port.service,
                f"[green]{port.status}[/green]"
            )

        console.print(table)



class NetScanner:
    TCP_PORTS = load_ports("tcp")
    UDP_PORTS = load_ports("udp")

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
        
    def scan_host_ports(self, host: Host):
        self.scan_tcp(host)
        self.scan_udp(host)

    def scan_tcp(self, host: Host):
        print(f"\nStarting TCP scan for {host.ip}...")

        host._last_discovered_tcp.clear()

        for port, service in self.TCP_PORTS.items():

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self._timeout)

            try:
                result = sock.connect_ex((host.ip, port))

                if result == 0:
                    status = "OPEN"

                elif result == errno.ECONNREFUSED:
                    status = "CLOSED"

                elif result in (errno.ETIMEDOUT, errno.EHOSTUNREACH, errno.ENETUNREACH):
                    status = "FILTERED"

                else:
                    status = "ERROR"

            except OSError:
                status = "ERROR"

            finally:
                sock.close()

            host._last_discovered_tcp.append(
                Port(port, service, status)
            )

    def scan_udp(self, host: Host):
        print(f"\nStarting UDP scan for {host.ip}...")

        host._last_discovered_udp.clear()

        for port, service in self.UDP_PORTS.items():

            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self._timeout)

            status = "UNKNOWN"

            try:
                sock.sendto(b"", (host.ip, port))
                sock.recvfrom(1024)

                status = "OPEN"

            except socket.timeout:
                status = "OPEN|FILTERED"

            except ConnectionRefusedError:
                status = "CLOSED"

            except OSError:
                status = "ERROR"

            finally:
                sock.close()

            host._last_discovered_udp.append(
                Port(port, service, status)
            )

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

        with ThreadPoolExecutor(max_workers=self._THREADS) as executor:

            futures = [
                executor.submit(host.resolve_hostname)
                for host in self._last_discovered_hosts.values()
            ]

            for future in as_completed(futures):
                future.result()

    # Main user functions
    def pingSweep(self, update=False):
        isWindows = platform.system().lower() == "windows"

        if not update:
            self._last_discovered_hosts.clear()

        for ip in self._usable_host:
            if self.ping(ip, isWindows=isWindows):
                if ip not in self._last_discovered_hosts:
                    self._last_discovered_hosts[ip] = Host(
                        ip=ip,
                        mac=self.get_mac(ip)
                    )

        self._resolve_hostnames()
        self._print_last_hosts_table()


    def arp_scan_network(self, hosts, update=False):
        if not update:
            self._last_discovered_hosts.clear()
        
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

        for sent, received in answered:
            ip = received.psrc
            mac = received.hwsrc
            
            if ip not in self._last_discovered_hosts:
                self._last_discovered_hosts[ip] = Host(
                                                    ip,
                                                    mac
                                                )
            else:
                # Update the MAC if necessary
                host = self._last_discovered_hosts[ip]
                if host.mac != mac:
                    host.mac = mac
                    host.vendor = get_vendor_from_mac_add(mac)

        self._resolve_hostnames()


    # Scanner class functions
    def get_last_hosts(self):
        return self._last_discovered_hosts.copy() # .copy() so it doesnt expose the internal dict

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
                host.mac or "Unknown",
                host.hostname,
                host.vendor or "Unknown"
            )

        Console().print(table)


if __name__ == "__main__":

    import sys
    import random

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

        scanner.arp_scan_network(hosts)
        scanner._print_last_hosts_table()

        print("[*] Refreshing with an arp scan the network results...")
        scanner.arp_scan_network(hosts, update=True)
        scanner._print_last_hosts_table()

        print("[*] Doing a ping sweep that updates the results...")
        scanner.pingSweep(update=True)
        scanner._print_last_hosts_table()
        
        
        hosts = list(scanner.get_last_hosts().values())
        last_hosts = random.sample(hosts, k=min(3, len(hosts)))

        if last_hosts:
            print("[*] Checking the open ports of randomly selected devices...")

            for host in last_hosts:
                scanner.scan_host_ports(host)
                host._print_last_host_ports()

        else:
            print("[!] No hosts available for port scanning.")


        print("[*] Doing a ping sweep with cleared hosts...")
        scanner.pingSweep()
        scanner._print_last_hosts_table()

        print("[*] Doing a ping sweep that updates the results...")
        scanner.pingSweep(update=True)
        scanner._print_last_hosts_table()

    except KeyboardInterrupt:
        print("\nScan interrupted.")
