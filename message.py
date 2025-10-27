from enum import Enum

class ClientMessageType(Enum):
    REQUEST = 1
    RESPONSE = 2
    ERROR = 3
    INSERT = 4
    SUCCESS = 5
    REGISTER = 6

class ClientMessage:
    def __init__(self, 
                 src_pid: int, 
                 dst_pid: int,
                 type: ClientMessageType,
                 payload: str): # payloads are serialized, but they can be anything
        self.src_pid = src_pid
        self.dst_pid = dst_pid
        self.type = type
        self.payload = payload

    def __repr__(self):
        return f"ClientMessage(src_pid={self.src_pid}, dst_pid={self.dst_pid}, type={self.type}, payload={self.payload})"
    
class MasterMessageType(Enum):
    LOOKUP = 1
    INSERT = 2
    DICTIONARY = 3
    WAIT = 4 # LOL this one is useless
    REGISTER = 5 # without register client ids, master cannot track clients
    RELEASE = 6 # this is synonymous with success, but it keeps the idiomatic symmetry
    TEARDOWN = 7

class MasterMessage:
    def __init__(self, 
                 src_pid: int, 
                 dst_pid: int,
                 type: MasterMessageType,
                 payload: str): # payloads are serialized, but they can be anything
        self.src_pid = src_pid
        self.dst_pid = dst_pid
        self.type = type
        self.payload = payload

    def __repr__(self):
        return f"MasterMessage(src_pid={self.src_pid}, dst_pid={self.dst_pid}, type={self.type}, payload={self.payload})"