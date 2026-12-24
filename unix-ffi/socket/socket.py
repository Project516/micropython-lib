from usocket import *
import usocket as _socket


_GLOBAL_DEFAULT_TIMEOUT = 30
IPPROTO_IP = 0
INADDR_ANY = 0
IP_ADD_MEMBERSHIP = 35
IP_DROP_MEMBERSHIP = 36

error = OSError


def _resolve_addr(addr):
    if isinstance(addr, (bytes, bytearray)):
        return addr
    family = _socket.AF_INET
    if len(addr) != 2:
        family = _socket.AF_INET6
    if addr[0] == "":
        a = "0.0.0.0" if family == _socket.AF_INET else "::"
    else:
        a = addr[0]
    a = getaddrinfo(a, addr[1], family)
    return a[0][4]


def inet_aton(addr):
    return inet_pton(AF_INET, addr)


def create_connection(addr, timeout=None, source_address=None):
    s = socket()
    # print("Address:", addr)
    ais = getaddrinfo(addr[0], addr[1])
    # print("Address infos:", ais)
    for ai in ais:
        try:
            s.connect(ai[4])
            return s
        except:
            pass


# This class does not inherit from the built-in one, because the C code of select
# and tls would then read the file number from the wrong place. The select and ssl
# modules of this library take the built-in socket out of it.
class _Socket:
    def __init__(self, sock):
        self._sock = sock

    def __getattr__(self, name):
        return getattr(self._sock, name)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._sock.close()

    def makefile(self, *args):
        return self

    def accept(self):
        s, addr = self._sock.accept()
        addr = _socket.sockaddr(addr)
        return (_Socket(s), (_socket.inet_ntop(addr[0], addr[1]), addr[2]))

    def bind(self, addr):
        return self._sock.bind(_resolve_addr(addr))

    def connect(self, addr):
        return self._sock.connect(_resolve_addr(addr))

    def sendall(self, data):
        data = memoryview(data)
        while data:
            data = data[self._sock.send(data) :]

    def sendto(self, data, addr):
        return self._sock.sendto(data, _resolve_addr(addr))


def socket(*args):
    sock = _socket.socket(*args)
    # A program that has the protocol from getaddrinfo also has the address from
    # there. The built-in requests and asyncio do this, and need the built-in socket.
    return sock if len(args) == 3 else _Socket(sock)
