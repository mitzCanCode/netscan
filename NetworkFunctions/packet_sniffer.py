from scapy.all import sniff  # Importing the 'sniff' function from the 'scapy' library for packet sniffing
from scapy.layers.inet import IP, TCP, UDP  # Importing specific layers from scapy for handling IP, TCP, and UDP packets
from scapy.layers.l2 import ARP, Ether  # Importing ARP and Ether layers from scapy for handling Ethernet and ARP packets
import time

packet_list = []  # Initializing an empty list to store packet information

class Packet: 
    def __init__(self, packet):
        self.packet = packet
        self.protocol = "Unknown"
        self.src_ip = "N/A"
        self.dst_ip = "N/A"
        self.src_mac = "N/A"
        self.dst_mac = "N/A"
        self.src_port = "N/A"
        self.dst_port = "N/A"
        
        self.timestamp = time.strftime("%d-%m-%Y_%H:%M:%S")  # Storing the timestamp of when the packet was captured
        
        if packet.haslayer(Ether):  # Checking if the packet has an Ethernet layer
            ether_layer = packet.getlayer(Ether)  # Extracting the Ethernet layer
            self.src_mac = ether_layer.src  # Extracting the source MAC address
            self.dst_mac = ether_layer.dst  # Extracting the destination MAC address
                
        # Determining the protocol of the packet based on its layers
        if packet.haslayer(TCP):
            self.protocol = "TCP"
            tcp_layer = packet.getlayer(TCP)  # Extracting the TCP layer
            self.src_port = tcp_layer.sport  # Extracting the source port
            self.dst_port = tcp_layer.dport  # Extracting the destination port
        elif packet.haslayer(UDP):
            self.protocol = "UDP"
            udp_layer = packet.getlayer(UDP)  # Extracting the UDP layer
            self.src_port = udp_layer.sport  # Extracting the source port
            self.dst_port = udp_layer.dport  # Extracting the destination port
        elif packet.haslayer(ARP):
            self.protocol = "ARP"
        elif packet.haslayer(IP):
            ip_layer = packet.getlayer(IP)  # Extracting the IP layer
            self.src_ip = ip_layer.src  # Extracting the source IP address
            self.dst_ip = ip_layer.dst  # Extracting the destination IP address
            self.protocol = "IP"
        else:  # Protocol not recognized
            self.protocol = packet.getlayer(0).name  # Extracting the name of the first layer
            
    def __str__(self):
        return f"Packet: {self.packet.summary()} | Source IP: {self.src_ip}{f':{self.src_port}' if self.src_port != 'N/A' else ''}  |  Source MAC: {self.src_mac} | Destination IP: {self.dst_ip}{f':{self.dst_port}' if self.dst_port != 'N/A' else ''}  |  Destination MAC: {self.dst_mac} | Protocol: {self.protocol} | Time: {self.timestamp}"  # Returning a formatted string representation of the packet information

class PacketSniffer:
    def __init__(self):
        self.packet_list = []    

    def add_packet(self, packet):  # Defining a callback function to process each sniffed packet
        pkt = Packet(packet)  # Creating an instance of the Packet class to extract packet information
        print(pkt)  # Printing the packet information to the console  
        self.packet_list.append(pkt)  
        

    def sniff_network(self, save: bool = False, name: str = "sniffed_packets.txt", interface: str = "eth0") -> None:
        # Start sniffing on the network interface (replace 'eth0' with your interface)
        sniff(prn=self.add_packet, store=0, iface=interface)  # Calling the 'sniff' function to capture packets with a callback to save the packets locally

        # If save flag is True, save sniffed packets to a file
        if save == True:
            with open(name, "w") as file:  # Opening a file in write mode to save packet information
                for pkt in self.packet_list:  # Iterating through the list of captured packets
                    file.write(str(pkt) + "\n")  # Writing each packet's string representation to the file


if __name__ == "__main__":  # Executing the following code if the script is run directly
    try: 
        
        sniffer = PacketSniffer()
        sniffer.sniff_network(interface="en0")  # Calling the sniff_network function to start packet sniffing
    except KeyboardInterrupt:  # Handling the KeyboardInterrupt exception to stop sniffing gracefully
        print("\nSniffing stopped.")
    except PermissionError:  # Handling the PermissionError exception to inform the user about insufficient permissions
        print("Permission denied. Please run the script with elevated privileges.")