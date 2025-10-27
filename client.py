import argparse
import pickle
import socket
import struct
import time

from constants import CLIENT_PORT_LIST, CLIENT_IP, MASTER_PORT, MASTER_ID
from message import ClientMessage, MasterMessage, MasterMessageType

def log(*msg):
    if DEBUG_MODE:
        print("[DEBUG]", *msg)
    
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

### MAIN INSTRUCTION EMITTER ###

# Upon startup, emit a register message to master
def emit_register(master_socket: socket.socket):
    message = MasterMessage(
        src_pid=CLIENT_ID,
        dst_pid=MASTER_ID,
        type=MasterMessageType.REGISTER,
        payload=CLIENT_ID  # payload is your client id
    )
    emit_to_master(master_socket, message)

if __name__ == "__main__":
    # Init
    local_socket = initialize_client()

    # Establish all necessary connections
    client_sockets, client_connection_objs = establish_client_connections(local_socket)

    # Establish master connection too
    master_socket = establish_master_connection()
    emit_register(master_socket)

    # Print saying all connections established
    print("All connections established on port", LOCAL_PORT, "with id:", CLIENT_ID)

    #for now, run proper teardown of all socket and connection objects
    for conn in client_connection_objs:
        conn.close()
    for sock in client_sockets:
        sock.close()
    local_socket.close()
    master_socket.close()

    log("Client on port", LOCAL_PORT, "shutdown complete.")