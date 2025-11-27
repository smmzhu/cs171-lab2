from enum import Enum

class ClientMessageType(Enum):
    REGISTER = 1
    HEALTH_CHECK_BLAST = 2
    HEALTH_CHECK_RESPONSE = 3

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

    def __str__(self):
        return self.__repr__()
    
class MasterMessageType(Enum):
    TEARDOWN = 1
    REGISTER = 2
    HEALTH_CHECK = 3 

class MasterMessageRequest:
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
        return f"MasterMessageRequest(src_pid={self.src_pid}, dst_pid={self.dst_pid}, type={self.type}, payload={self.payload})"

class MasterMessageResponse:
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
        return f"MasterMessageResponse(src_pid={self.src_pid}, dst_pid={self.dst_pid}, type={self.type}, payload={self.payload})"

PID_TO_PORT = {
    1: 5001,
    2: 5002,
    3: 5003,
    4: 5004,
}

PORT_TO_PID = {v: k for k, v in PID_TO_PORT.items()}