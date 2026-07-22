#!/usr/bin/env python3
"""CLI for Multicall3 batch operations on EVM chains."""

import argparse
import json
import sys

from multicall.builder import Call, Multicall3Builder
from multicall.encoder import encode_call_data


def cmd_read(args):
    """Execute batched read calls."""
    builder = Multicall3Builder(rpc_url=args.rpc)
    calls = json.loads(args.calls)

    print(f"Chain ID: {builder.chain_id}")
    print(f"Block: {builder.block_number}")
    print(f"Calls: {len(calls)}")
    print("---")

    results = builder.aggregate_read(calls)

    for i, (call, result) in enumerate(zip(calls, results)):
        func = call["function"]
        target = call["target"][:10] + "..."
        if result.success:
            decoded = result.decoded
            if isinstance(decoded, (list, tuple)) and len(decoded) == 1:
                decoded = decoded[0]
            print(f"[{i}] {target} {func} => {decoded}")
        else:
            print(f"[{i}] {target} {func} => REVERTED ({result.error})")

    if args.json:
        output = []
        for i, (call, result) in enumerate(zip(calls, results)):
            output.append({
                "index": i,
                "target": call["target"],
                "function": call["function"],
                "success": result.success,
                "return_data": result.return_data.hex() if result.return_data else None,
                "decoded": str(result.decoded) if result.decoded else None,
                "error": result.error,
            })
        print("\n" + json.dumps(output, indent=2))


def cmd_write(args):
    """Execute batched write calls."""
    builder = Multicall3Builder(rpc_url=args.rpc)
    calls = json.loads(args.calls)

    if not args.key:
        print("ERROR: --key required for write mode", file=sys.stderr)
        sys.exit(1)

    print(f"Chain ID: {builder.chain_id}")
    print(f"Calls: {len(calls)}")

    if args.dry_run:
        print("Mode: DRY RUN (simulation only)")
    print("---")

    result = builder.aggregate_write(
        calls=calls,
        private_key=args.key,
        value=args.value or 0,
        dry_run=args.dry_run,
    )

    if args.dry_run:
        print(f"Simulation: {result['status']}")
        if result.get("return_data"):
            print(f"Return data: {result['return_data']}")
    else:
        print(f"Status: {result['status']}")
        print(f"Tx Hash: {result['tx_hash']}")
        print(f"Gas Used: {result['gas_used']}")
        print(f"Block: {result['block_number']}")
        if result.get("effective_gas_price"):
            gwei = result["effective_gas_price"] / 1e9
            print(f"Gas Price: {gwei:.2f} gwei")

    if args.json:
        print("\n" + json.dumps(result, indent=2))


def cmd_balances(args):
    """Query ETH or token balances for multiple addresses."""
    builder = Multicall3Builder(rpc_url=args.rpc)
    addresses = json.loads(args.addresses)

    print(f"Chain ID: {builder.chain_id}")
    print(f"Addresses: {len(addresses)}")
    print("---")

    if args.token:
        print(f"Token: {args.token}")
        balances = builder.get_token_balances(args.token, addresses)
    else:
        balances = builder.get_eth_balances(addresses)

    for addr, bal in zip(addresses, balances):
        if bal >= 1e18:
            print(f"{addr}: {bal / 1e18:.6f}")
        else:
            print(f"{addr}: {bal}")

    if args.json:
        data = [{"address": a, "balance": str(b)} for a, b in zip(addresses, balances)]
        print("\n" + json.dumps(data, indent=2))


def cmd_encode(args):
    """Encode a function call to calldata."""
    data = encode_call_data(args.function, json.loads(args.args) if args.args else [])
    print(f"Selector: 0x{data[:4].hex()}")
    print(f"Calldata: 0x{data.hex()}")
    print(f"Length: {len(data)} bytes")


def main():
    parser = argparse.ArgumentParser(
        description="Multicall3 batch builder — batch EVM contract calls",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Read USDC balances for 3 addresses
  python multicall.py read --rpc https://eth.llamarpc.com --calls '[
    {"target":"0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48","function":"balanceOf(address)","args":["0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"],"return_types":["uint256"]}
  ]'

  # Get ETH balances for multiple wallets
  python multicall.py balances --rpc https://eth.llamarpc.com --addresses '["0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045","0xAb5801a7D398351b8bE11C439e05C5b3259aeC9B"]'

  # Encode a function call
  python multicall.py encode --function "transfer(address,uint256)" --args '["0xRecipient",1000000]'
        """,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # read
    p_read = subparsers.add_parser("read", help="Batch read calls (free, no tx)")
    p_read.add_argument("--rpc", required=True, help="RPC endpoint URL")
    p_read.add_argument("--calls", required=True, help="JSON array of call objects")
    p_read.add_argument("--json", action="store_true", help="Also print JSON output")
    p_read.set_defaults(func=cmd_read)

    # write
    p_write = subparsers.add_parser("write", help="Batch write calls (sends tx)")
    p_write.add_argument("--rpc", required=True, help="RPC endpoint URL")
    p_write.add_argument("--calls", required=True, help="JSON array of call objects")
    p_write.add_argument("--key", help="Private key (hex)")
    p_write.add_argument("--value", type=int, default=0, help="ETH value in wei")
    p_write.add_argument("--dry-run", action="store_true", help="Simulate only")
    p_write.add_argument("--json", action="store_true", help="Also print JSON output")
    p_write.set_defaults(func=cmd_write)

    # balances
    p_bal = subparsers.add_parser("balances", help="Batch ETH/token balance queries")
    p_bal.add_argument("--rpc", required=True, help="RPC endpoint URL")
    p_bal.add_argument("--addresses", required=True, help="JSON array of addresses")
    p_bal.add_argument("--token", help="ERC-20 token address (omit for ETH)")
    p_bal.add_argument("--json", action="store_true", help="Also print JSON output")
    p_bal.set_defaults(func=cmd_balances)

    # encode
    p_enc = subparsers.add_parser("encode", help="Encode function call to calldata")
    p_enc.add_argument("--function", required=True, help="e.g. transfer(address,uint256)")
    p_enc.add_argument("--args", default="[]", help="JSON array of arguments")
    p_enc.set_defaults(func=cmd_encode)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
