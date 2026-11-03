import time
from ivy.std_api import IvyInit, IvyStart, IvySendMsg, IvyStop

try:
    IvyInit("IvyTestClient")
    IvyStart("127.255.255.255:2010")

    time.sleep(2)

    count = IvySendMsg('say="Bonjour"')
    print(f"Message sent. Matching agents: {count}")

    time.sleep(1)

finally:
    IvyStop()