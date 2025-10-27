import socket
import argparse
from constants import CLIENT_PORT_LIST, MASTER_PORT, MASTER_IP

def log(*msg):
    if DEBUG_MODE:
        print("[DEBUG]", *msg)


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
    connection_objs = {}

    expected_connections = len(CLIENT_PORT_LIST)
    for _ in range(expected_connections):
        conn, addr = master_socket.accept()
        connection_objs[addr] = conn
        log(f"Accepted connection from {addr} on master port {MASTER_PORT}")

    return connection_objs

if __name__ == "__main__":
    # Init
    master_socket = initialize_master()

    # Establish all necessary connections
    connections = establish_connections(master_socket)

    # Print saying all connections established
    print("All client connections established with master.")
    
    # for now, just tear down after establishing connections
    for conn in connections.values():
        conn.close()
    master_socket.close()

    log("Master shutdown complete.")