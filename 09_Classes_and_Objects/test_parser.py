from cisco_parser import CiscoDevice

r1 = CiscoDevice(ip='192.168.4.111', username='admin', password='admin')
r2 = CiscoDevice(ip='192.168.4.121', username='admin', password='admin')

for router in (r1, r2):
    router.connect()
    print(f"--- {router.ip} ---")
    print("Hostname:", router.hostname())
    print("Version :", router.version())
    router.disconnect()
