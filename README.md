# multicall3-builder

Batch multiple EVM contract calls into a single RPC request or transaction using [Multicall3](https://github.com/mds1/multicall). Reduces RPC overhead for reads and gas costs for writes.

## What It Does

**Read mode** — bundle N `eth_call` requests into 1. Query token balances, allowances, contract state across dozens of addresses in one round-trip.

**Write mode** — bundle N transactions into 1. Execute multiple contract interactions atomically — either all succeed or all revert.

## Install

```bash
pip install web3
git clone https://github.com/miasus-agentic/multicall3-builder.git
cd multicall3-builder
```

## Usage

### Read calls (no gas, free)

```bash
# Query USDC balance for 3 addresses on Ethereum
python multicall.py read \
  --rpc https://eth.llamarpc.com \
  --calls '[
    {"target":"0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48","function":"balanceOf(address)","args":["0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"]},
    {"target":"0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48","function":"balanceOf(address)","args":["0xAb5801a7D398351b8bE11C439e05C5b3259aeC9B"]},
    {"target":"0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48","function":"balanceOf(address)","args":["0x742d35Cc6634C0532925a3b844Bc9e7595f2bD0e"]}
  ]'
```

### Write calls (requires private key, sends tx)

```bash
# Batch approve + transfer in one atomic tx
python multicall.py write \
  --rpc https://eth.llamarpc.com \
  --key $PRIVATE_KEY \
  --calls '[
    {"target":"0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48","function":"approve(address,uint256)","args":["0xRecipient",1000000]},
    {"target":"0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48","function":"transfer(address,uint256)","args":["0xRecipient",500000]}
  ]'
```

### From Python

```python
from multicall import Multicall3Builder

builder = Multicall3Builder(rpc_url="https://eth.llamarpc.com")

# Read
results = builder.aggregate_read([
    {"target": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
     "function": "balanceOf(address)",
     "args": ["0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"]},
    {"target": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
     "function": "decimals()",
     "args": []},
])
for r in results:
    print(r["return_data"])
```

## Architecture

```
multicall3-builder/
├── multicall.py          # CLI entrypoint
├── multicall/
│   ├── __init__.py
│   ├── builder.py        # Core Multicall3 wrapper (read + write)
│   ├── encoder.py        # ABI encoding/decoding helpers
│   └── constants.py      # Multicall3 address, ABI, chain configs
└── tests/
    └── test_builder.py
```

**Multicall3 contract** is deployed at `0xcA11bde05977b3631167028862bE2a173976CA11` on 100+ chains (Ethereum, Arbitrum, Optimism, Base, Polygon, BSC, Avalanche, etc.). This tool auto-uses that address.

## Supported Chains

Any EVM chain with Multicall3 deployed. Works out of the box with:
- Ethereum, Arbitrum, Optimism, Base, Polygon, BSC, Avalanche, Gnosis, Fantom, zkSync, Scroll, Linea, Blast, Mode, and more.

## Key Features

- **Zero config** — just point at any RPC URL
- **Auto ABI resolution** — uses 4byte.directory or inline ABI fragments
- **Atomic writes** — `aggregate3` with `allowFailure=false` for all-or-nothing execution
- **Partial results** — `aggregate3` with `allowFailure=true` to get what succeeds
- **Gas estimation** — pre-simulates write batches before broadcasting
- **Type-safe decoding** — handles uint256, address, bool, bytes, tuples, arrays

## License

MIT
