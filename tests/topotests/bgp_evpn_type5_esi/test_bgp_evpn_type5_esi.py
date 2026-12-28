#!/usr/bin/env python
# SPDX-License-Identifier: ISC

"""
r1 receives an EVPN type-5 route with an ESI as overlay index and advertises
it to another neighbor. The NLRI, with the ESI, must not change.
"""

import os
import sys

import pytest

CWD = os.path.dirname(os.path.realpath(__file__))
sys.path.append(os.path.join(CWD, "../"))

# pylint: disable=C0413
from lib.topogen import Topogen, get_topogen

pytestmark = [pytest.mark.bgpd]


def build_topo(tgen):
    switch = tgen.add_switch("s1")
    switch.add_link(tgen.add_router("r1"))
    switch.add_link(tgen.add_host("peers", "10.0.0.2/24", "via 10.0.0.1"))


def setup_module(mod):
    tgen = Topogen(build_topo, mod.__name__)
    tgen.start_topology()
    tgen.gears["r1"].load_frr_config(os.path.join(CWD, "r1/frr.conf"))
    tgen.start_router()


def teardown_module(_mod):
    get_topogen().stop_topology()


def test_bgp_evpn_type5_esi():
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    peers = tgen.gears["peers"]
    peers.run("ip address add 10.0.0.3/24 dev peers-eth0")
    output = peers.run(
        "timeout 90 python3 {}".format(os.path.join(CWD, "raw_peers.py"))
    )

    assert "received" in output, "r1 did not advertise the route: " + output
    routes = dict(line.split() for line in output.splitlines())
    assert routes["received"] == routes["sent"]


if __name__ == "__main__":
    sys.exit(pytest.main(["-s"] + sys.argv[1:]))
