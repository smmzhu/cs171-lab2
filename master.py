import pickle
import struct
import socket
import argparse
import asyncio
from constants import CLIENT_ID_LIST, CLIENT_PORT_LIST, MASTER_ID, MASTER_PORT, MASTER_IP
from message import ClientMessage, MasterMessageRequest, MasterMessageType
from master_rpcs import handle_health_check, handle_teardown

def log(*msg):
    if DEBUG_MODE:
        print("[DEBUG on port", MASTER_PORT, "]", *msg)


# initialize master port and expose it
def initialize_master():
    global DEBUG_MODE
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--debug", action="store_true", help="Enable debug logging")

    args = parser.parse_args()
    DEBUG_MODE = args.debug
    log(f"MASTER_PORT set to {MASTER_PORT}")

    # spin up a server to listen on MASTER_PORT
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((MASTER_IP, MASTER_PORT))
    s.listen()
    log(f"Master listening on port {MASTER_PORT}...")

    return s

# similar to client.py's establish_connections, but for master
def establish_connections(master_socket):
    # serve to all clients
    connection_objs = []

    expected_connections = len(CLIENT_ID_LIST)
    for _ in range(expected_connections):
        conn, addr = master_socket.accept()
        connection_objs.append(conn)
        log(f"Accepted connection from {addr} on master port {MASTER_PORT}")

    return connection_objs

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

INSTRUCTION_STR = """
1. Health Check — tells a client to blast, then receive successes.
2. Exit — shuts down the master and all clients.
Enter instruction: """

def main_loop():
    print("Entering main instruction processing loop...\n")
    while True:
        user_input = input(INSTRUCTION_STR).strip()
        print("\n")
        if user_input == "1":
            handle_health_check(connections)
        elif user_input == "2":
            print("Exiting main loop...\n")
            break
        else:
            print("Invalid instruction. Please try again.\n")

if __name__ == "__main__":
    # Init
    master_socket = initialize_master()

    # Establish all necessary connections
    connections = establish_connections(master_socket)
    temp = {}
    for conn in connections:
        message = receive_msg(conn)
        temp[message.src_pid] = conn
    connections = temp # map client_id to connection object

    # Print saying all connections established
    print("All client connections established with master.\n")

    # Enter main instruction loop
    main_loop()

    # TEARDOWN
    handle_teardown(connections)
    for conn in connections.values():
        conn.close()
    master_socket.close()

    log("Master shutdown complete.")