from src.network_model import create_ieee39_network


# Create the network
net = create_ieee39_network()


# Display basic information
print("IEEE 39-Bus Network")
print("-------------------")

print(f"Number of buses: {len(net.bus)}")
print(f"Number of lines: {len(net.line)}")
print(f"Number of generators: {len(net.gen)}")
print(f"Number of loads: {len(net.load)}")