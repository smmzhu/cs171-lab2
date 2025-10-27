import pickle
import struct
import socket
import argparse
from constants import CLIENT_ID_LIST, CLIENT_PORT_LIST, MASTER_PORT, MASTER_IP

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

# the schema is a 2d list: 
# - insert 3 A 3 gets parsed into: ["insert", "3", "A", "3"]
# - that gets appended to the list of instructions
def parse_from_file(filename):
    instructions = []
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                instruction = line.split()
                instructions.append(instruction)
    log(f"Parsed {len(instructions)} instructions from {filename}")
    return instructions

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

### MAIN INSTRUCTION HANDLERS ###
def handle_lookup(perm: int, client_id: int, connections):
    pass  # implement lookup logic here

def handle_insert(perm: int, grade: int, client_id: int, connections):
    pass  # implement insert logic here

def handle_dictionary(client_id: int, connections):
    pass  # implement dictionary logic here

def wait(seconds: int):
    pass  # implement wait logic here

if __name__ == "__main__":
    # Init
    master_socket = initialize_master()
    instructions = parse_from_file("testinput.txt")

    # Establish all necessary connections
    connections = establish_connections(master_socket)
    temp = {}
    for conn in connections:
        message = receive_msg(conn)
        temp[message.src_pid] = conn
    connections = temp # map client_id to connection object

    # Print saying all connections established
    print("All client connections established with master.\n")

    # main loop to process instructions
    for instr in instructions:
        command = instr[0].lower()
        if command == "lookup":
            perm = int(instr[1])
            client_id = int(instr[2])
            handle_lookup(perm, client_id, connections)
        elif command == "insert":
            perm = int(instr[1])
            grade = str(instr[2]) # TODO: they may change grade to int later
            client_id = int(instr[3])
            handle_insert(perm, grade, client_id, connections)
        elif command == "dictionary":
            client_id = int(instr[1])
            handle_dictionary(client_id, connections)
        elif command == "wait":
            seconds = int(instr[1])
            wait(seconds)
        else:
            log(f"Unknown instruction: {instr}")

    # TEARDOWN
    for conn in connections.values():
        conn.close()
    master_socket.close()

    log("Master shutdown complete.")