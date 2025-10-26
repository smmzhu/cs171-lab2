import socket
from constants import CLIENT_PORT_LIST, MASTER_PORT, MASTER_IP

# initialize master port and expose it
def initialize_master():
    print(f"MASTER_PORT set to {MASTER_PORT}")

    # spin up a server to listen on MASTER_PORT
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((MASTER_IP, MASTER_PORT))
    s.listen()
    print(f"Master listening on port {MASTER_PORT}...")

    return s

# similar to client.py's establish_connections, but for master
def establish_connections(master_socket):
    # serve to all clients
    connection_objs = []

    expected_connections = len(CLIENT_PORT_LIST)
    for _ in range(expected_connections):
        conn, addr = master_socket.accept()
        connection_objs.append(conn)
        print(f"Accepted connection from {addr} on master port {MASTER_PORT}")

    return connection_objs

if __name__ == "__main__":
    # Init
    master_socket = initialize_master()

    # Establish all necessary connections
    connections = establish_connections(master_socket)

    # for now, just tear down after establishing connections
    for conn in connections:
        conn.close()
    master_socket.close()

    print("Master shutdown complete.")