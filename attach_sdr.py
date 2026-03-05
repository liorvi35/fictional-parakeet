import ssl
import atexit
from pyVim.connect import SmartConnect, Disconnect
from pyVmomi import vim

# -------- CONFIGURATION --------

ESXI_HOST = "ESXI_IP"
USERNAME = "root"
PASSWORD = "PASSWORD"

VM_NAME = "linux-slave"
NETWORK_NAME = "SDR_NET_1"

# --------------------------------


def wait_for_task(task):
    """Wait until a vSphere task finishes"""
    while task.info.state not in [vim.TaskInfo.State.success, vim.TaskInfo.State.error]:
        continue

    if task.info.state == vim.TaskInfo.State.error:
        raise Exception(task.info.error.msg)


def get_obj(content, vimtype, name):
    """Find object by name"""
    container = content.viewManager.CreateContainerView(
        content.rootFolder, vimtype, True
    )
    for obj in container.view:
        if obj.name == name:
            return obj
    return None


def connect():
    """Connect to ESXi"""
    context = ssl._create_unverified_context()

    si = SmartConnect(
        host=ESXI_HOST,
        user=USERNAME,
        pwd=PASSWORD,
        sslContext=context
    )

    atexit.register(Disconnect, si)
    return si


def attach_network(vm, network):
    """Attach a new VMXNET3 NIC"""

    nic_spec = vim.vm.device.VirtualDeviceSpec()
    nic_spec.operation = vim.vm.device.VirtualDeviceSpec.Operation.add

    nic = vim.vm.device.VirtualVmxnet3()
    nic.key = -1
    nic.addressType = "generated"

    nic.backing = vim.vm.device.VirtualEthernetCard.NetworkBackingInfo()
    nic.backing.network = network
    nic.backing.deviceName = NETWORK_NAME

    nic.connectable = vim.vm.device.VirtualDevice.ConnectInfo()
    nic.connectable.startConnected = True
    nic.connectable.allowGuestControl = True
    nic.connectable.connected = True

    nic_spec.device = nic

    spec = vim.vm.ConfigSpec()
    spec.deviceChange = [nic_spec]

    print("Attaching SDR network to VM...")

    task = vm.ReconfigVM_Task(spec=spec)
    wait_for_task(task)

    print("NIC successfully attached.")


def main():

    si = connect()
    content = si.RetrieveContent()

    print("Searching for VM...")
    vm = get_obj(content, [vim.VirtualMachine], VM_NAME)

    if vm is None:
        raise Exception("VM not found")

    print("Searching for network...")
    network = get_obj(content, [vim.Network], NETWORK_NAME)

    if network is None:
        raise Exception("Network not found")

    attach_network(vm, network)


if __name__ == "__main__":
    main()
