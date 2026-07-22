"""Core Multicall3 builder — batch read and write calls."""

from dataclasses import dataclass, field
from typing import Any

from web3 import Web3

from .constants import MULTICALL3_ABI, MULTICALL3_ADDRESS
from .encoder import auto_decode, decode_return_data, encode_call_data


@dataclass
class Call:
    """A single contract call."""

    target: str
    function: str
    args: list = field(default_factory=list)
    return_types: list[str] = field(default_factory=list)

    def encoded(self) -> bytes:
        return encode_call_data(self.function, self.args)


@dataclass
class CallResult:
    """Result of a single call within a batch."""

    success: bool
    return_data: bytes
    decoded: Any = None
    error: str | None = None


class Multicall3Builder:
    """Batch multiple EVM contract calls via Multicall3.

    Args:
        rpc_url: JSON-RPC endpoint URL
        multicall_address: Override Multicall3 address (default: standard deployment)
    """

    def __init__(self, rpc_url: str, multicall_address: str | None = None):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        self.address = multicall_address or MULTICALL3_ADDRESS
        self.contract = self.w3.eth.contract(
            address=self.w3.to_checksum_address(self.address),
            abi=MULTICALL3_ABI,
        )

    @property
    def chain_id(self) -> int:
        return self.w3.eth.chain_id

    @property
    def block_number(self) -> int:
        return self.w3.eth.block_number

    def _prepare_calls(self, calls: list[dict | Call]) -> list[tuple]:
        """Convert call dicts/Call objects into Multicall3 tuple format."""
        prepared = []
        for c in calls:
            if isinstance(c, dict):
                call = Call(
                    target=c["target"],
                    function=c["function"],
                    args=c.get("args", []),
                    return_types=c.get("return_types", []),
                )
            else:
                call = c
            prepared.append(
                (
                    self.w3.to_checksum_address(call.target),
                    True,  # allowFailure
                    call.encoded(),
                )
            )
        return prepared

    def aggregate_read(self, calls: list[dict | Call]) -> list[CallResult]:
        """Execute multiple read calls in a single RPC request.

        Args:
            calls: List of dicts with 'target', 'function', 'args', optional 'return_types'

        Returns:
            List of CallResult with decoded return data
        """
        prepared = self._prepare_calls(calls)
        result = self.contract.functions.tryAggregate(prepared).call()

        outputs = []
        for i, (success, return_data) in enumerate(result):
            cr = CallResult(success=success, return_data=return_data)
            if success:
                c = calls[i]
                types = c.get("return_types", []) if isinstance(c, dict) else c.return_types
                if types:
                    cr.decoded = decode_return_data(types, return_data)
                else:
                    cr.decoded = auto_decode(return_data)
            else:
                cr.error = "call reverted"
            outputs.append(cr)
        return outputs

    def aggregate_write(
        self,
        calls: list[dict | Call],
        private_key: str,
        value: int = 0,
        gas_price: int | None = None,
        max_fee_per_gas: int | None = None,
        max_priority_fee_per_gas: int | None = None,
        dry_run: bool = False,
    ) -> dict:
        """Execute multiple write calls in a single atomic transaction.

        Args:
            calls: List of dicts with 'target', 'function', 'args'
            private_key: Sender private key (hex string with or without 0x)
            value: ETH value to send with the tx (in wei)
            gas_price: Legacy gas price (mutually exclusive with EIP-1559 params)
            max_fee_per_gas: EIP-1559 max fee
            max_priority_fee_per_gas: EIP-1559 priority fee
            dry_run: If True, simulate only (eth_call), don't broadcast

        Returns:
            Dict with tx_hash, gas_used, block_number (or simulation result)
        """
        if not private_key.startswith("0x"):
            private_key = "0x" + private_key

        account = self.w3.eth.account.from_key(private_key)
        prepared = self._prepare_calls(calls)

        # Build tx
        func = self.contract.functions.aggregate3(prepared)
        tx = func.build_transaction(
            {
                "from": account.address,
                "value": value,
                "nonce": self.w3.eth.get_transaction_count(account.address),
                "chainId": self.chain_id,
            }
        )

        # Gas pricing
        if gas_price:
            tx["gas"] = self.w3.eth.estimate_gas(tx)
            tx["gasPrice"] = gas_price
            if "maxFeePerGas" in tx:
                del tx["maxFeePerGas"]
            if "maxPriorityFeePerGas" in tx:
                del tx["maxPriorityFeePerGas"]
        else:
            if max_fee_per_gas:
                tx["maxFeePerGas"] = max_fee_per_gas
            if max_priority_fee_per_gas:
                tx["maxPriorityFeePerGas"] = max_priority_fee_per_gas
            tx["gas"] = self.w3.eth.estimate_gas(tx)

        if dry_run:
            result = self.w3.eth.call(tx)
            return {"status": "simulation_ok", "return_data": result.hex()}

        signed = self.w3.eth.account.sign_transaction(tx, private_key)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        return {
            "status": "success" if receipt["status"] == 1 else "reverted",
            "tx_hash": tx_hash.hex(),
            "gas_used": receipt["gasUsed"],
            "block_number": receipt["blockNumber"],
            "effective_gas_price": receipt.get("effectiveGasPrice"),
        }

    def get_eth_balances(self, addresses: list[str]) -> list[int]:
        """Batch query ETH balances for multiple addresses.

        Args:
            addresses: List of checksummed or non-checksummed addresses

        Returns:
            List of balances in wei
        """
        calls = [
            Call(
                target=self.address,
                function="getEthBalance(address)",
                args=[self.w3.to_checksum_address(addr)],
                return_types=["uint256"],
            )
            for addr in addresses
        ]
        results = self.aggregate_read(calls)
        return [r.decoded[0] if r.success else 0 for r in results]

    def get_token_balances(self, token: str, addresses: list[str]) -> list[int]:
        """Batch query ERC-20 balances for multiple addresses.

        Args:
            token: Token contract address
            addresses: List of wallet addresses

        Returns:
            List of balances in token's smallest unit
        """
        calls = [
            Call(
                target=self.address,
                function="balanceOf(address)",
                args=[self.w3.to_checksum_address(addr)],
                return_types=["uint256"],
            )
            for addr in addresses
        ]
        # Override target to token contract
        for c in calls:
            c.target = self.w3.to_checksum_address(token)
        results = self.aggregate_read(calls)
        return [r.decoded[0] if r.success else 0 for r in results]
