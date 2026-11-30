# qa-verifier DG7 round 5: bring the loopback interface up in a fresh network namespace (no `ip` binary here).
import fcntl, socket, struct
SIOCGIFFLAGS, SIOCSIFFLAGS, IFF_UP = 0x8913, 0x8914, 0x1
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
ifr = struct.pack("16sh", b"lo", 0)
flags = struct.unpack("16sh", fcntl.ioctl(s, SIOCGIFFLAGS, ifr))[1]
fcntl.ioctl(s, SIOCSIFFLAGS, struct.pack("16sh", b"lo", flags | IFF_UP))
print("lo flags", hex(struct.unpack("16sh", fcntl.ioctl(s, SIOCGIFFLAGS, ifr))[1]))
