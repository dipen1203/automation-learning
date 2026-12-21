from multiprocessing import connection
import platform
import sys
import importlib.metadata

print(f"\n###### Install Library Information ######\n")
for dist in importlib.metadata.distributions():
    print(f"{dist.metadata['Name']} {dist.metadata['Version']}")

    print(f"\n###### Python Environment Information ######\n")
    print(f"Python Version: {sys.version}")
    print(f"Python Implementation: {platform.python_implementation()}")
    print(f"Executable Path: {sys.executable}")
    print(f"Platform: {platform.platform()} {platform.release()}\n\n")
##################################
from netmiko import ConnectHandler

cisco_device = {
    "device_type": "cisco_ios",
    "host": "192.168.4.111",
    "username": "admin",
    "password": "admin",
}

try:
    print("Connecting to the device... ")
    net_connect = ConnectHandler(**cisco_device)
    output = net_connect.send_command("show version")
    print(output)

    net_connect.disconnect()
    print("Disconnected from the device.")
    
except Exception as e:
    print(f"Error occurred: {e}")