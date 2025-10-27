import argparse
import socket
import time

from constants import CLIENT_PORT_LIST, CLIENT_IP, MASTER_PORT

def log(*msg):
    if DEBUG_MODE:
        print("[DEBUG]", *msg)
    
# initialize your own port and expose it
def initialize_client():
    global LOCAL_PORT, DEBUG_MODE

    # receive the input port with the -p flag
    parser = argparse.ArgumentParser()
    parser.add_argument("-p", "--port", type=int, required=True, help="Port number for this client")
    parser.add_argument("-d", "--debug", action="store_true", help="Enable debug logging")

    args = parser.parse_args()    
    LOCAL_PORT = args.port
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
    foreign_sockets = {}
    connection_objs = {}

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
                foreign_sockets[port] = s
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
            connection_objs[addr] = conn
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

if __name__ == "__main__":
    # Init
    local_socket = initialize_client()

    # Establish all necessary connections
    client_sockets, client_connection_objs = establish_client_connections(local_socket)

    # Establish master connection too
    master_socket = establish_master_connection()

    # Print saying all connections established
    print("All connections established on port", LOCAL_PORT)

    #for now, run proper teardown of all socket and connection objects
    for conn in client_connection_objs.values():
        conn.close()
    for sock in client_sockets.values():
        sock.close()
    local_socket.close()
    master_socket.close()

    log("Client on port", LOCAL_PORT, "shutdown complete.")