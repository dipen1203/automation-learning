from pprint import pprint
import sys
import time
import traceback
from paramiko import client, ssh_exception
import socket
import datetime

new_cmd = ['show ip interface brief']

def cisco_cmd_executor(hostname, commands, username, password):
    try:
        print(f"Connecting to the device {hostname}..")
        now = datetime.datetime.now().replace(microsecond=0)
        current_conf_file = f"{now}_{hostname}.txt"
        ssh_client = client.SSHClient()
        ssh_client.set_missing_host_key_policy(client.AutoAddPolicy())
        ssh_client.connect(
            hostname=hostname,
            port=22,
            username=username,
            password=password,
            look_for_keys=False,
            allow_agent=False
        )

        print(f"Connected to the device {hostname}")
        device_access = ssh_client.invoke_shell()
        time.sleep(1)
        device_access.send("terminal len 0\n")
        time.sleep(1)
        if device_access.recv_ready():
            device_access.recv(65535)

        output = ""
        with open(current_conf_file, 'w') as cmd_data:
            for cmd in commands:
                device_access.send(f"{cmd}\n")
                time.sleep(2)
                while device_access.recv_ready():
                    output += device_access.recv(65535).decode('utf-8', errors='ignore')
                    time.sleep(0.5)
                cmd_data.write(output)
                print(output)
        ssh_client.close()

        print("### Parsed output is ###")
        output_list = output.splitlines()
        int_parsed_list = []
        for interface in output_list:
            intf = interface.split()
            if len(intf) >= 6 and intf[0] != 'Interface':
                intf_dict = {
                    'int_name': intf[0],
                    'ip': intf[1],
                    'status': intf[-2]
                }
                int_parsed_list.append(intf_dict)

        pprint(int_parsed_list)

    except ssh_exception.NoValidConnectionsError:
        print("SSH Port not reachable")
    except socket.gaierror:
        print("Check the hostname")
    except ssh_exception.AuthenticationException:
        print("Authentication failed, check credentials")
    except Exception:
        print("Exception Occurred")
        traceback.print_exc()

cisco_cmd_executor('192.168.4.111', new_cmd, 'admin', 'admin')