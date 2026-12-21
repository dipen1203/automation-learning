from mcp.server import MCPServer
from netmiko import ConnectHandler
# from dotenv import load_dotenv
# import json, os

# load_dotenv()
from device_inventory import devices
mcp = MCPServer("NetworkDeviceController")

def get_credentials(hostname):
    return devices.get(hostname)

def connect_and_run(ip, username, password, command):
    device = {
        "device_type": "cisco_ios",
        "host": ip,
        "username": username,
        "password": password
    }
    try:
        with ConnectHandler(**device) as net_connect:
            return net_connect.send_command(command)
    except Exception as e:
        return f"Error connecting to device: {ip}. Exception: {str(e)}"
    

# d1 = get_credentials("r1")
# print(connect_and_run(d1["ip"], d1["username"], d1["password"], "show version"))
# print(d1)

# d2 = get_credentials("r2")
# print(connect_and_run(d2["ip"], d2["username"], d2["password"], "show version"))
# print(d2)


def connect_and_config(ip, username, password, command):
    device = {
        "device_type": "cisco_ios",
        "host": ip,
        "username": username,
        "password": password
    }
    try:
        with ConnectHandler(**device) as net_connect:
            return net_connect.send_config_set(command)
    except Exception as e:
        return f"Error connecting to device {ip}: {str(e)}"

@mcp.tool()
def run_command(hostname, command):
    """Run any CLI command on the device (e.g., show version, show run)"""
    creds = get_credentials(hostname)
    if not creds:
        return f"Device '{hostname}' not found."
    return connect_and_run(creds["ip"], creds["username"], creds["password"], command)

# print(run_command("r2", "show ip interface brief"))

@mcp.tool()
def get_interface_status(hostname):
    """Get IP interface status from the network device"""
    creds = get_credentials(hostname)
    if not creds:
        return f"Device '{hostname}' not found."
    return connect_and_run(creds["ip"], creds["username"], creds["password"], "show ip interface brief")

@mcp.tool()
def get_route_details(hostname):
    """Get routing table from the network device"""
    creds = get_credentials(hostname)
    if not creds:
        return f"Device '{hostname}' not found."
    return connect_and_run(creds["ip"], creds["username"], creds["password"], "show ip route")


@mcp.tool()
def assign_ip_address_xe(hostname, interface, ip_address, subnet_mask):
    """Assign an IP address to a specified interface on device type ios_xe"""
    creds = get_credentials(hostname)
    if not creds:
        return f"Device '{hostname}' not found."
    config_commands = [
        f"interface {interface}",
        f"ip address {ip_address} {subnet_mask}",
    ]
    
    result = connect_and_config(creds["ip"], creds["username"], creds["password"], config_commands)
    return f"IP address {ip_address} assigned to {interface} on {hostname}\n{result}"


@mcp.tool()
def delete_loopback_interface_xe(hostname, interface):
    """Delete a specified loopback interface on device_type cisco_ios_xe"""
    creds = get_credentials(hostname)
    if not creds:
        return f"Device '{hostname}' not found."
    
    config_commands = [
        f"no interface {interface}",
    ]
    
    result = connect_and_config(creds["ip"], creds["username"], creds["password"], config_commands)
    return f"Loopback interface {interface} deleted on {hostname}\n{result}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
