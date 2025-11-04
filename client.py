import argparse
import pickle
import socket
import struct
import time
import select

from constants import CLIENT_PORT_LIST, CLIENT_IP, CLIENT_PORT_TO_ID, MASTER_PORT, MASTER_ID
from message import ClientMessage, MasterMessage, ClientMessageType, MasterMessageType

def log(*msg):
    if DEBUG_MODE:
        print(f"[DEBUG on port {LOCAL_PORT}]", *msg)
    
# initialize your own port and expose it
def initialize_client():
    global LOCAL_PORT, DEBUG_MODE, CLIENT_ID

    # receive the input port with the -p flag
    parser = argparse.ArgumentParser()
    parser.add_argument("-i", "--id", type=int, required=True, help="Client ID")
    parser.add_argument("-p", "--port", type=int, required=True, help="Port number for this client")
    parser.add_argument("-d", "--debug", action="store_true", help="Enable debug logging")

    args = parser.parse_args()    
    LOCAL_PORT = args.port
    CLIENT_ID = args.id
    DEBUG_MODE = args.debug
    log(f"LOCAL_PORT set to {LOCAL_PORT}")

    # spin up a server to listen on LOCAL_PORT
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((CLIENT_IP, LOCAL_PORT))
    s.listen()
    log(f"Listening on port {LOCAL_PORT}...")

    return s


def establish_client_connections(local_socket):
    # in a round robin, connect to other clients
    # note that they may not be up yet, so do 3 retries with 1,2,4 second delays
    foreign_sockets = []
    connection_objs = []

    backoff_times = [1, 2, 4]

    # attempt to connect to all other clients
    for port in CLIENT_PORT_LIST:
        if port == LOCAL_PORT:
            continue  # skip your own port

        connected = False
        for backoff in backoff_times:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect((CLIENT_IP, port))
                foreign_sockets.append(s)
                log(f"Connected to client on port {port}")
                connected = True
                break
            except ConnectionRefusedError:
                log(f"Connection to port {port} refused, retrying in {backoff} seconds...")
                time.sleep(backoff)

        if not connected:
            log(f"Failed to connect to client on port {port} after retries.")
    
    # be sure to also accept incoming connections from other clients
    expected_connections = len(CLIENT_PORT_LIST) - 1  # excluding self
    for _ in range(expected_connections):
        try:
            local_socket.settimeout(5)  # timeout to avoid hanging indefinitely
            conn, addr = local_socket.accept()
            connection_objs.append(conn)
            log(f"Accepted connection from {addr} on port {LOCAL_PORT}")
        except socket.timeout:
            log(f"Timeout on port {LOCAL_PORT} while waiting for incoming connections.")
            break

    return foreign_sockets, connection_objs

def establish_master_connection():
    master_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    master_socket.connect((CLIENT_IP, MASTER_PORT))
    log(f"Connected to master on port {MASTER_PORT}")
    return master_socket

def emit_to_master(master_socket: socket.socket, message: MasterMessage):
    pickled_message = pickle.dumps(message)
    msg_len = struct.pack('!I', len(pickled_message))
    master_socket.sendall(msg_len + pickled_message)

def emit_to_client(client_socket: socket.socket, message: ClientMessage):
    pickled_message = pickle.dumps(message)
    msg_len = struct.pack('!I', len(pickled_message))
    client_socket.sendall(msg_len + pickled_message)

# utility function to receive a complete message
def recvall(sock: socket.socket, n: int):
    data = bytearray()
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data.extend(packet)
    return data

def receive_msg(sock: socket.socket):
    # First, read the length of the incoming message (4 bytes)
    raw_msglen = recvall(sock, 4)
    if not raw_msglen:
        return None
    msglen = struct.unpack('!I', raw_msglen)[0]
    # Now read the actual message data
    data = recvall(sock, msglen)
    return pickle.loads(data)



### MAIN INSTRUCTION EMITTER ###

# This controls all the emission and reception of messages
def main_listener_loop(master_socket: socket.socket, client_sockets: list, client_connection_objs: list):
    sockets_list = [master_socket] + client_connection_objs

    while True:
        read_sockets, _, _ = select.select(sockets_list, [], [])

        for notified_socket in read_sockets:
            message = receive_msg(notified_socket)

            if message is None:
                log("Connection closed by the other side.")
                sockets_list.remove(notified_socket)
                notified_socket.close()
                continue
        
            if isinstance(message, MasterMessage):
                if message.type == MasterMessageType.LOOKUP:
                    handle_master_lookup(master_socket, message)
                elif message.type == MasterMessageType.INSERT:
                    handle_master_insert(master_socket, client_sockets, message)
                elif message.type == MasterMessageType.DICTIONARY:
                    handle_master_dictionary(master_socket)
                elif message.type == MasterMessageType.TEARDOWN:
                    log("Received TEARDOWN from master. Exiting listener loop.")
                    return
                else:
                    log("Unknown MasterMessage type received.")
                    raise Exception("Unknown MasterMessage type received: " + str(message.type))
            elif isinstance(message, ClientMessage):
                if message.type == ClientMessageType.REQUEST:
                    handle_client_request()
                elif message.type == ClientMessageType.INSERT:
                    handle_client_insert(notified_socket, message)
                else:
                    log("Unknown ClientMessage type received.")
                    raise Exception("Unknown ClientMessage type received: " + str(message.type))
            else:
                log("Unknown message type received.")
                raise Exception("Unknown message type received: " + str(message))

# Upon startup, emit a register message to master
def emit_register(master_socket: socket.socket):
    message = MasterMessage(
        src_pid=CLIENT_ID,
        dst_pid=MASTER_ID,
        type=MasterMessageType.REGISTER,
        payload=CLIENT_ID  # payload is your client id
    )
    emit_to_master(master_socket, message)

## Master handlers ##
def handle_master_lookup(master_socket: socket.socket, message: MasterMessage):
    global local_dict
    
    payload = {"perm": message.payload["perm"], "grade": local_dict.get(message.payload["perm"], None)}
    reply_message = MasterMessage(
        src_pid=CLIENT_ID,
        dst_pid=MASTER_ID,
        type=MasterMessageType.LOOKUP,
        payload=payload
    )
    emit_to_master(master_socket, reply_message)

def handle_master_insert(master_socket: socket.socket, client_sockets: list, message: MasterMessage):
    # 1. blast all other clients with REQUEST message
    # 2. wait for REPLY from all other clients
    # 3. blast inserts to all clients (also insert locally)
    # 4. wait for success from all clients
    # 5. emit release to master

    # FUCK that i wrote a simplified solution
    # LOL due to synchronicity, the new paradigm will be:
    # 1. blast insert to all clients (also insert locally)
    # 2. wait for success from all clients
    # 3. emit success to master
    global local_dict
    perm = message.payload["perm"]
    grade = message.payload["grade"]

    # 1. blast insert to all clients (also insert locally)
    local_dict[perm] = grade
    for client_socket in client_sockets:
        emit_to_client(client_socket, ClientMessage(
            src_pid=CLIENT_ID,
            dst_pid=CLIENT_PORT_TO_ID[client_socket.getpeername()[1]],
            type=ClientMessageType.INSERT,
            payload={"perm": perm, "grade": grade}
        ))

    # 2. wait for success from all clients
    for client_socket in client_sockets:
        message = receive_msg(client_socket)
        if message is None or message.type != ClientMessageType.SUCCESS:
            log("Failed to insert grade for", perm)
            return

    # 3. emit success to master
    emit_success_to_master(master_socket)

def handle_master_dictionary(master_socket: socket.socket):
    global local_dict

    payload = {"dict": local_dict}
    message = MasterMessage(
        src_pid=CLIENT_ID,
        dst_pid=MASTER_ID,
        type=MasterMessageType.DICTIONARY,
        payload=payload
    )
    emit_to_master(master_socket, message)

## Client handlers ##
def handle_client_request():
    pass  # implement client request handling logic here

def handle_client_insert(notified_socket: socket.socket, message: ClientMessage):
    # update the local dict and emit success back
    global local_dict
    perm = message.payload["perm"]
    grade = message.payload["grade"]
    local_dict[perm] = grade
    log(f"Inserted grade for perm {perm}: {grade}")
    emit_success_to_client(notified_socket)

def emit_success_to_client(client_socket: socket.socket):
    message = ClientMessage(
        src_pid=CLIENT_ID,
        dst_pid=client_socket.getpeername()[1],
        type=ClientMessageType.SUCCESS,
        payload=None
    )
    emit_to_client(client_socket, message)

def emit_success_to_master(master_socket: socket.socket):
    message = MasterMessage(
        src_pid=CLIENT_ID,
        dst_pid=MASTER_ID,
        type=MasterMessageType.SUCCESS,
        payload=None
    )
    emit_to_master(master_socket, message)

if __name__ == "__main__":
    try:
        global local_dict
        #TODO: add lamport clock support

        # Init
        local_socket = initialize_client()
        local_dict = {}

        # Establish all necessary connections
        # note that my convention is to emit to servers, which means connection_objs is not gonna be used lol
        # update: connection_objs receive, client_sockets emit
        client_sockets, client_connection_objs = establish_client_connections(local_socket)

        # Establish master connection too
        master_socket = establish_master_connection()
        emit_register(master_socket)

        # Print saying all connections established
        print("All connections established on port", LOCAL_PORT, "with id:", CLIENT_ID)

        # Enter main listener loop
        main_listener_loop(master_socket, client_sockets, client_connection_objs)

        #for now, run proper teardown of all socket and connection objects
        print("Tearing down client on port", LOCAL_PORT)
        for conn in client_connection_objs:
            conn.close()
        for sock in client_sockets:
            sock.close()
        local_socket.close()
        master_socket.close()

        log("Client on port", LOCAL_PORT, "shutdown complete.")
    except Exception as e:
        with open(f"output.txt", "a") as f:
            f.write(f"Client on port {LOCAL_PORT} encountered an error: {e}\n")
        log("Client on port", LOCAL_PORT, "encountered an error:", e)