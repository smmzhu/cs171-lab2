from message import PID_TO_PORT, ClientMessageType, MasterMessageRequest, MasterMessageResponse, MasterMessageType, ClientMessage
import pickle
import socket
import struct
import time
import select
from constants import MASTER_ID
def log(*msg, CLIENT_ID):
    RPC_DEBUG = True # Set to True to enable RPC debug logs
    if RPC_DEBUG:
        print(f"[RPC DEBUG on client {CLIENT_ID}]", *msg)

def handle_master_health_check(master_socket: socket.socket, client_sockets_egress: list[socket.socket], client_sockets_ingress: list[socket.socket], message: MasterMessageRequest, CLIENT_ID: int, LOCAL_PORT: int):
    log(f"Handling health check request from master {message.src_pid}", CLIENT_ID=CLIENT_ID)
    # Blast to all other clients
    for client_socket in client_sockets_egress:
        blast_message = ClientMessage(
            src_pid=CLIENT_ID,
            dst_pid=-1,  # broadcast
            type=ClientMessageType.HEALTH_CHECK_BLAST,
            payload=None)
        emit_to_client(client_socket, blast_message)
        log(f"Sent health check blast to client socket", CLIENT_ID=CLIENT_ID)

    # Synchronously wait for responses, or time out after 2 seconds
    responses = 0
    start_time = time.time()
    while time.time() - start_time < 2:
        readable_sockets, _, _ = select.select(client_sockets_ingress, [], [], 2 - (time.time() - start_time))
        for sock in readable_sockets:
            response_message = receive_msg(sock)

            if isinstance(response_message, ClientMessage) and response_message.type == ClientMessageType.HEALTH_CHECK_RESPONSE:
                responses += 1
                log(f"Received health check response from client {response_message.src_pid}", CLIENT_ID=CLIENT_ID)
            else:
                log(f"Received unexpected message during health check: {response_message}", CLIENT_ID=CLIENT_ID)
                raise Exception("Unexpected message during health check: " + str(response_message))

    # Send response back to master
    response_message = MasterMessageResponse(
        src_pid=CLIENT_ID,
        dst_pid=MASTER_ID,
        type=MasterMessageType.HEALTH_CHECK,
        payload={
            "success": responses == len(client_sockets_ingress),
            "responses": responses
        }
    )
    
    emit_to_master(master_socket, response_message)

def handle_client_health_check(master_socket: socket.socket, client_sockets: list[socket.socket], message: ClientMessage, CLIENT_ID: int, LOCAL_PORT: int):
    log(f"Handling health check blast from client {message.src_pid}", CLIENT_ID=CLIENT_ID)
    # Upon receiving a health check blast, respond back to that client
    response_message = ClientMessage(
        src_pid=CLIENT_ID,
        dst_pid=message.src_pid,
        type=ClientMessageType.HEALTH_CHECK_RESPONSE,
        payload=None
    )

    # find right socket to respond on
    for client_socket in client_sockets:
        if client_socket.getpeername()[1] == PID_TO_PORT[message.src_pid]:
            emit_to_client(client_socket, response_message)
            return
    
    raise Exception("Could not find socket to respond to health check blast from client " + str(message.src_pid))

# Upon startup, emit a register message to master
def handle_register(master_socket: socket.socket, CLIENT_ID: int):
    message = MasterMessageResponse(
        src_pid=CLIENT_ID,
        dst_pid=MASTER_ID,
        type=MasterMessageType.REGISTER,
        payload=CLIENT_ID  # payload is your client id
    )
    emit_to_master(master_socket, message)




### ---  Utility functions to emit messages --- ###
def emit_to_master(master_socket: socket.socket, message: MasterMessageResponse):
    pickled_message = pickle.dumps(message)
    msg_len = struct.pack('!I', len(pickled_message))
    master_socket.sendall(msg_len + pickled_message)

def emit_to_client(client_socket: socket.socket, message: ClientMessage):
    pickled_message = pickle.dumps(message)
    msg_len = struct.pack('!I', len(pickled_message))
    client_socket.sendall(msg_len + pickled_message)

def receive_msg(sock: socket.socket):
    # First, read the length of the incoming message (4 bytes)
    raw_msglen = recvall(sock, 4)
    if not raw_msglen:
        return None
    msglen = struct.unpack('!I', raw_msglen)[0]
    # Now read the actual message data
    data = recvall(sock, msglen)
    return pickle.loads(data)

def recvall(sock: socket.socket, n: int):
    data = bytearray()
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data.extend(packet)
    return data