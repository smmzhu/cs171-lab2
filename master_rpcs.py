import socket
import struct
import pickle
from message import MasterMessageRequest, MasterMessageType
from constants import MASTER_ID, MASTER_PORT

def log(*msg):
    RPC_DEBUG_MODE = False  # Set to True to enable debug logging
    if RPC_DEBUG_MODE:
        print("[DEBUG on port", MASTER_PORT, "]", *msg)

def handle_health_check(connections):
    print("Client ids: ", list(connections.keys()))
    client_id = int(input("Enter client id to health check: ").strip())
    if client_id not in connections:
        print(f"Client id {client_id} not found in connections.\n")
        return
    
    # prep health check message
    message = MasterMessageRequest(
        src_pid=MASTER_ID,
        dst_pid=client_id,
        type=MasterMessageType.HEALTH_CHECK,
        payload=None
    )
    
    # send health check message
    emit_to_client(connections[client_id], message)
    log(f"Sent HEALTH_CHECK to client {client_id}")

def handle_teardown(connections):
    for client_id, client_socket in connections.items():
        message = MasterMessageRequest(
            src_pid=MASTER_ID,
            dst_pid=client_id,
            type=MasterMessageType.TEARDOWN,
            payload=None
        )
        emit_to_client(client_socket, message)
        log(f"Sent TEARDOWN to client {client_id}")

# helper
def emit_to_client(client_socket: socket.socket, message: MasterMessageRequest):
    pickled_message = pickle.dumps(message)
    msg_len = struct.pack('!I', len(pickled_message))
    client_socket.sendall(msg_len + pickled_message)