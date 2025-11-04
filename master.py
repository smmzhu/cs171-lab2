import pickle
import struct
import socket
import argparse
from constants import CLIENT_ID_LIST, CLIENT_PORT_LIST, MASTER_ID, MASTER_PORT, MASTER_IP
from message import ClientMessage, MasterMessage, MasterMessageType
import time

def log(*msg):
    if DEBUG_MODE:
        print("[DEBUG on port", MASTER_PORT, "]", *msg)



# initialize master port and expose it
def initialize_master():
    global DEBUG_MODE
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--debug", action="store_true", help="Enable debug logging")
    parser.add_argument("-p", "--port", type=int, default=MASTER_PORT, help="Set the master port")

    args = parser.parse_args()
    DEBUG_MODE = args.debug
    log(f"MASTER_PORT set to {args.port}")

    # spin up a server to listen on MASTER_PORT
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((MASTER_IP, args.port))
    s.listen()
    log(f"Master listening on port {args.port}...")

    # one more thing: make sure output.txt is empty at start
    with open("output.txt", "w") as f:
        f.write("")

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

def emit_to_client(client_socket: socket.socket, message: MasterMessage):
    pickled_message = pickle.dumps(message)
    msg_len = struct.pack('!I', len(pickled_message))
    client_socket.sendall(msg_len + pickled_message)

def wait_for_success(client_socket: socket.socket):
    response = receive_msg(client_socket)
    if response and response.type == MasterMessageType.SUCCESS:
        log(f"Received SUCCESS from client {response.src_pid}")
    else:
        raise Exception("Expected SUCCESS message from client")

def process_instruction(instruction, connections):
    command = instruction[0].lower()
    log("Processing instruction:", instruction)
    if command == "lookup":
        perm = int(instruction[1])
        client_id = int(instruction[2])
        handle_lookup(perm, client_id, connections)
    elif command == "insert":
        perm = int(instruction[1])
        grade = str(instruction[2]) # TODO: they may change grade to int later
        client_id = int(instruction[3])
        handle_insert(perm, grade, client_id, connections)
    elif command == "dictionary":
        client_id = int(instruction[1])
        handle_dictionary(client_id, connections)
    elif command == "wait":
        seconds = int(instruction[1])
        wait(seconds)
    elif command == "input":
        # these fuckers dont know how to format their test cases
        # so theres a one-off instruction that does nothing
        # ignore it 
        return
    else:
        print(f"Unknown instruction: {instruction}")
        raise Exception("Unknown instruction: " + str(instruction))


### MAIN INSTRUCTION HANDLERS ###
def handle_lookup(perm: int, client_id: int, connections):
    payload = {"perm": perm}

    message = MasterMessage(
        src_pid=MASTER_ID,
        dst_pid=client_id,
        type=MasterMessageType.LOOKUP,
        payload=payload
    )

    log(f"Emitting LOOKUP message to client {client_id}: {message}")
    emit_to_client(connections[client_id], message)
    response_msg = receive_msg(connections[client_id])
    log(f"Finished processing LOOKUP instruction for client {client_id}")

    emit_to_output_file(MasterMessageType.LOOKUP, response_msg)

def handle_insert(perm: int, grade: int, client_id: int, connections):
    payload = {"perm": perm, "grade": grade}

    message = MasterMessage(
        src_pid=MASTER_ID,
        dst_pid=client_id,
        type=MasterMessageType.INSERT,
        payload=payload
    )

    log(f"Emitting INSERT message to client {client_id}: {message}")
    emit_to_client(connections[client_id], message)
    wait_for_success(connections[client_id])
    emit_to_output_file(MasterMessageType.INSERT, message)
    log(f"Finished processing INSERT instruction for client {client_id}")

def handle_dictionary(client_id: int, connections):
    message = MasterMessage(
        src_pid=MASTER_ID,
        dst_pid=client_id,
        type=MasterMessageType.DICTIONARY,
        payload=None
    )

    log(f"Emitting DICTIONARY message to client {client_id}: {message}")
    emit_to_client(connections[client_id], message)
    response_msg = receive_msg(connections[client_id])
    log(f"Finished processing DICTIONARY instruction for client {client_id}")

    emit_to_output_file(MasterMessageType.DICTIONARY, response_msg)

def emit_teardown(connections):
    for client_id, client_socket in connections.items():
        message = MasterMessage(
            src_pid=MASTER_ID,
            dst_pid=client_id,
            type=MasterMessageType.TEARDOWN,
            payload=None
        )
        emit_to_client(client_socket, message)
        log(f"Sent TEARDOWN to client {client_id}")

def wait(seconds: int):
    time.sleep(seconds)

def emit_to_output_file(messageType: MasterMessageType, message: MasterMessage):
    if messageType == MasterMessageType.LOOKUP:
        # example formatting: LOOKUP <3, A>
        # 3 is the perm, A is the grade
        perm = message.payload["perm"]
        grade = message.payload["grade"]
        with open("output.txt", "a") as f:
            f.write(f"LOOKUP <{perm}, {grade}>\n")
        
    elif messageType == MasterMessageType.DICTIONARY:
        # example formatting: "{'3': 'a', '1': 'b'}"
        dictionary = message.payload["dict"]  # assuming payload is a dict of perm: grade
        output_string = "{"
        for k, v in dictionary.items():
            output_string += f"'{k}': '{v}', "
        output_string = output_string.rstrip(", ")  # remove trailing comma and space
        output_string += "}\n"
        with open("output.txt", "a") as f:
            f.write(output_string)

    elif messageType == MasterMessageType.INSERT:
        # example formatting: SUCCESS <insert 3 A 3>
        perm = message.payload["perm"]
        grade = message.payload["grade"]
        receiving_pid = message.dst_pid
        with open("output.txt", "a") as f:
            f.write(f"SUCCESS <insert {perm} {grade} {receiving_pid}>\n")
    else:
        raise Exception("emit_to_output_file called with unsupported messageType: " + str(messageType))

if __name__ == "__main__":
    try:
    
        # Init
        master_socket = initialize_master()
        instructions = parse_from_file("input.txt")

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
        for instruction in instructions:
            process_instruction(instruction, connections)

        # TEARDOWN
        emit_teardown(connections)
        for conn in connections.values():
            conn.close()
        master_socket.close()

        log("Master shutdown complete.")
    except Exception as e:
        inputDump = ""
        with open("input.txt", "r") as f:
            inputDump = f.read()
        with open(f"output.txt", "a") as f:
            f.write(f"Master encountered an error: {e}\n")
            f.write(f"Input that caused the error: {inputDump}\n")
        log("Master encountered an error:", e)