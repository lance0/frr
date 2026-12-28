#!/usr/bin/env python3
# SPDX-License-Identifier: ISC

"""
Two minimal BGP speakers. 10.0.0.2 sends an EVPN type-5 route with an ESI,
10.0.0.3 prints the type-5 route that it receives from r1.
"""

import socket
import struct
import time

OPEN, UPDATE, KEEPALIVE = 1, 2, 4

NLRI = (
    b"\x05\x22"  # type-5, 34 bytes
    + struct.pack("!H4sH", 1, socket.inet_aton("10.0.0.2"), 1)  # RD
    + bytes.fromhex("00112233445566778899")  # ESI
    + struct.pack("!I", 0)  # Ethernet tag
    + b"\x18"  # prefix length
    + socket.inet_aton("192.0.2.0")
    + socket.inet_aton("0.0.0.0")  # gateway IP
    + b"\x00\x00\x00"  # label
)


def send(sock, kind, body=b""):
    sock.sendall(b"\xff" * 16 + struct.pack("!HB", 19 + len(body), kind) + body)


def receive(sock):
    header = sock.recv(19, socket.MSG_WAITALL)
    if len(header) < 19:
        raise ConnectionError("r1 closed the connection")
    length, kind = struct.unpack("!16xHB", header)
    return kind, sock.recv(length - 19, socket.MSG_WAITALL)


def establish(address, asn):
    sock = socket.create_connection(("10.0.0.1", 179), 10, (address, 0))
    # Multiprotocol capability, AFI 25 (L2VPN), SAFI 70 (EVPN)
    params = bytes.fromhex("0206 0104 0019 00 46")
    router_id = socket.inet_aton(address)
    send(
        sock,
        OPEN,
        struct.pack("!BHH4sB", 4, asn, 180, router_id, len(params)) + params,
    )
    kind = None
    while kind != KEEPALIVE:
        kind, _ = receive(sock)
        if kind == OPEN:
            send(sock, KEEPALIVE)
    return sock


def establish_retry(address, asn):
    while True:
        try:
            return establish(address, asn)
        except OSError:
            # bgpd is not ready yet
            time.sleep(1)


def main():
    receiver = establish_retry("10.0.0.3", 65003)
    sender = establish_retry("10.0.0.2", 65002)

    # ORIGIN IGP, AS_PATH 65002, route target 65002:1
    attrs = bytes.fromhex("40010100 4002040201fdea c010080002fdea00000001")
    # MP_REACH_NLRI, AFI 25, SAFI 70, next hop 10.0.0.2
    mp_reach = bytes.fromhex("0019 46 04 0a000002 00") + NLRI
    attrs += b"\x80\x0e" + bytes([len(mp_reach)]) + mp_reach
    send(sender, UPDATE, struct.pack("!HH", 0, len(attrs)) + attrs)

    receiver.settimeout(60)
    while True:
        kind, body = receive(receiver)
        if kind == UPDATE and NLRI[:2] in body:
            start = body.index(NLRI[:2])
            print("sent", NLRI.hex())
            print("received", body[start : start + len(NLRI)].hex())
            return


if __name__ == "__main__":
    main()
