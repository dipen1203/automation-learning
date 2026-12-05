import re
import time
from paramiko import client


class CiscoDevice:
    def __init__(self, ip, username, password, port=22):
        self.ip = ip
        self.username = username
        self.password = password
        self.port = port
        self.ssh_client = None
        self.shell = None
        self._version_output = ""

    def connect(self):
        print(f"Connecting to {self.ip}...")
        self.ssh_client = client.SSHClient()
        self.ssh_client.set_missing_host_key_policy(client.AutoAddPolicy())
        self.ssh_client.connect(
            hostname=self.ip,
            port=self.port,
            username=self.username,
            password=self.password,
            look_for_keys=False,
            allow_agent=False,
        )
        self.shell = self.ssh_client.invoke_shell()
        time.sleep(1)
        self.shell.send("terminal length 0\n")
        time.sleep(1)
        if self.shell.recv_ready():
            self.shell.recv(65535)

    def _get_show_version(self):
        if not self._version_output:
            self.shell.send("show version\n")
            time.sleep(2)
            while self.shell.recv_ready():
                self._version_output += self.shell.recv(65535).decode("utf-8", errors="ignore")
                time.sleep(0.5)
        return self._version_output

    def version(self):
        output = self._get_show_version()
        match = re.search(r"Cisco .+ Software, Version (\S+)", output)
        return match.group(1) if match else "Version not found"

    def hostname(self):
        output = self._get_show_version()
        match = re.search(r"(\S+) uptime is", output)
        return match.group(1) if match else "Hostname not found"

    def disconnect(self):
        if self.ssh_client:
            self.ssh_client.close()


if __name__ == "__main__":
    r1 = CiscoDevice(ip='192.168.4.111', username='admin', password='admin')
    r2 = CiscoDevice('192.168.4.121', 'admin', 'admin')

    for router in (r1, r2):
        router.connect()
        print("Hostname:", router.hostname())
        print("Version :", router.version())
        router.disconnect()
