"""ABI encoding/decoding helpers for function calls."""

import re
from web3 import Web3


def parse_function_signature(sig: str) -> tuple[str, list[str]]:
    """Parse 'functionName(type1,type2)' into (name, [type1, type2])."""
    match = re.match(r"^(\w+)\(([^)]*)\)$", sig.strip())
    if not match:
        raise ValueError(f"Invalid function signature: {sig}")
    name = match.group(1)
    params_str = match.group(2).strip()
    if not params_str:
        return name, []
    types = [t.strip() for t in params_str.split(",")]
    return name, types


def encode_call_data(function_sig: str, args: list) -> bytes:
    """Encode function call data from signature and args.

    Args:
        function_sig: e.g. 'transfer(address,uint256)'
        args: e.g. ['0xAddr', 1000000]

    Returns:
        Encoded calldata bytes (4-byte selector + ABI-encoded args)
    """
    w3 = Web3()
    func_name, param_types = parse_function_signature(function_sig)
    sig_str = f"{func_name}({','.join(param_types)})"
    selector = w3.keccak(text=sig_str)[:4]
    if not param_types:
        return bytes(selector)
    encoded_args = w3.codec.encode(param_types, args)
    return bytes(selector + encoded_args)


def decode_return_data(types: list[str], data: bytes) -> tuple:
    """Decode return data based on expected types.

    Args:
        types: e.g. ['uint256', 'address']
        data: raw return bytes

    Returns:
        Decoded tuple of values
    """
    w3 = Web3()
    if not types or not data:
        return ()
    return w3.codec.decode(types, data)


def auto_decode(data: bytes) -> list:
    """Best-effort decode — try common return type patterns."""
    w3 = Web3()
    if not data:
        return []
    if len(data) == 32:
        val = int.from_bytes(data, "big")
        if val == 0 or val == 1:
            return [{"type": "bool", "value": bool(val)}]
        # Heuristic: if first 12 bytes are zeros AND value >= 2^96, likely address
        if data[:12] == b"\x00" * 12 and val >= (1 << 96):
            return [{"type": "address", "value": w3.to_checksum_address("0x" + data[12:].hex())}]
        return [{"type": "uint256", "value": val}]
    try:
        decoded = w3.codec.decode(["bytes"], data)
        return [{"type": "bytes", "value": decoded[0].hex()}]
    except Exception:
        return [{"type": "raw", "value": data.hex()}]
