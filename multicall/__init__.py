from .builder import Call, CallResult, Multicall3Builder
from .constants import MULTICALL3_ABI, MULTICALL3_ADDRESS
from .encoder import auto_decode, decode_return_data, encode_call_data

__all__ = [
    "Multicall3Builder",
    "Call",
    "CallResult",
    "MULTICALL3_ADDRESS",
    "MULTICALL3_ABI",
    "encode_call_data",
    "decode_return_data",
    "auto_decode",
]
