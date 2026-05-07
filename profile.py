"""Redis persistence experiment topology.

5-node bare-metal setup for studying how Redis persistence configurations
(AOF off / everysec / always, RDB on / off) affect throughput, tail latency,
replication lag, and failover recovery time.

Topology
--------
  redis-0, redis-1, redis-2 : run redis-server + redis-sentinel
                              (start as primary + 2 replicas; Sentinel quorum=2)
  client-0, client-1        : run memtier_benchmark as load generators

All nodes share a single private LAN (10.10.1.0/24). Hostnames are resolvable
across the LAN via CloudLab's auto-generated /etc/hosts.

Instructions
------------
1. Push this directory (profile.py + bootstrap.sh) to a git repo.
2. On CloudLab: Experiments -> Create Experiment Profile -> link to the repo.
3. Instantiate. Default hwType is c220g5 (Wisconsin); change via the form if
   your cluster doesn't have it.
"""

import geni.portal as portal
import geni.rspec.pg as rspec

pc = portal.Context()
request = pc.makeRequestRSpec()

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------
pc.defineParameter(
    "hwType",
    "Hardware type",
    portal.ParameterType.NODETYPE,
    "c220g5",
    longDescription=(
        "Bare-metal node type. c220g5 (Wisconsin) and xl170 (Utah) are good "
        "defaults: both have NVMe SSDs, which keeps AOF=always tail latency "
        "in a measurable range. Avoid VM types - fsync behavior under "
        "virtualization will not reflect real Redis deployments."
    ),
)

pc.defineParameter(
    "osImage",
    "OS image",
    portal.ParameterType.IMAGE,
    "urn:publicid:IDN+emulab.net+image+emulab-ops//UBUNTU22-64-STD",
)

pc.defineParameter(
    "numClients",
    "Number of client (load generator) nodes",
    portal.ParameterType.INTEGER,
    2,
    longDescription=(
        "Two clients lets one drive steady-state load while the other runs "
        "the failover-injection script without contaminating measurements. "
        "Drop to 1 if your cluster quota is tight."
    ),
)

params = pc.bindParameters()

# ---------------------------------------------------------------------------
# LAN
# ---------------------------------------------------------------------------
# Single private LAN. No artificial bandwidth cap or latency injection - we
# want to measure Redis behavior, not a synthetic network.
lan = request.LAN("lan0")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def add_node(name, ip):
    node = request.RawPC(name)
    node.hardware_type = params.hwType
    node.disk_image = params.osImage

    iface = node.addInterface("if0")
    iface.addAddress(rspec.IPv4Address(ip, "255.255.255.0"))
    lan.addInterface(iface)

    # bootstrap.sh ships in the same git repo; CloudLab mounts the repo at
    # /local/repository on every node.
    node.addService(
        rspec.Execute(shell="bash", command="/local/repository/bootstrap.sh")
    )
    return node

# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
# Redis data nodes (Sentinel will be co-located on these).
for i in range(3):
    add_node("redis-{}".format(i), "10.10.1.{}".format(10 + i))

# Client / load-generator nodes.
for i in range(params.numClients):
    add_node("client-{}".format(i), "10.10.1.{}".format(20 + i))

pc.printRequestRSpec(request)
