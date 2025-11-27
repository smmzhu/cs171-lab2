import argparse
import pickle
import socket
import struct
import time
import select

from client_rpcs import handle_master_health_check, handle_client_health_check, handle_register
from constants import CLIENT_PORT_LIST, CLIENT_IP, MASTER_PORT, MASTER_ID
from message import ClientMessage, MasterMessageRequest, MasterMessageResponse, MasterMessageType, ClientMessageType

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

# This controls all the emission and reception of messages
def main_listener_loop(master_socket: socket.socket, client_sockets_egress: list[socket.socket], client_sockets_ingress: list[socket.socket]):
    sockets_list = [master_socket] + client_sockets_ingress

    while True:
        read_sockets, _, _ = select.select(sockets_list, [], [])

        log("Message received on one of the sockets.")
        for notified_socket in read_sockets:
            message = receive_msg(notified_socket)

            log("Messaged removed from buffer.")

            if message is None:
                log("Connection closed by the other side.")
                sockets_list.remove(notified_socket)
                notified_socket.close()
                continue

            #TODO: support different master message types as you go
            if isinstance(message, MasterMessageRequest) and message.type == MasterMessageType.HEALTH_CHECK:
                handle_master_health_check(master_socket, client_sockets_egress, client_sockets_ingress, message, CLIENT_ID, LOCAL_PORT)
            elif isinstance(message, ClientMessage) and message.type == ClientMessageType.HEALTH_CHECK_BLAST:
                handle_client_health_check(master_socket, client_sockets_egress, message, CLIENT_ID, LOCAL_PORT)
            elif isinstance(message, MasterMessageRequest) and message.type == MasterMessageType.TEARDOWN:
                return
            else:
                log("Unknown message type received.")
                raise Exception("Unknown message type received: " + str(message))

if __name__ == "__main__":
    # Init
    local_socket = initialize_client()

    # Establish all necessary connections
    client_sockets_egress, client_sockets_ingress = establish_client_connections(local_socket)

    # Establish master connection too
    master_socket = establish_master_connection()
    handle_register(master_socket, CLIENT_ID)

    # Print saying all connections established
    print("All connections established on port", LOCAL_PORT, "with id:", CLIENT_ID)

    # Enter main listener loop
    main_listener_loop(master_socket, client_sockets_egress, client_sockets_ingress)

    #for now, run proper teardown of all socket and connection objects
    print("Tearing down client on port", LOCAL_PORT)
    for conn in client_sockets_ingress:
        conn.close()
    for sock in client_sockets_egress:
        sock.close()
    local_socket.close()
    master_socket.close()

    log("Client on port", LOCAL_PORT, "shutdown complete.")