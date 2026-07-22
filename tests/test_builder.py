"""Tests for encoder and builder."""

import unittest
from multicall.encoder import parse_function_signature, encode_call_data, decode_return_data, auto_decode


class TestEncoder(unittest.TestCase):
    def test_parse_signature(self):
        name, types = parse_function_signature("transfer(address,uint256)")
        self.assertEqual(name, "transfer")
        self.assertEqual(types, ["address", "uint256"])

    def test_parse_no_args(self):
        name, types = parse_function_signature("decimals()")
        self.assertEqual(name, "decimals")
        self.assertEqual(types, [])

    def test_encode_transfer(self):
        data = encode_call_data(
            "transfer(address,uint256)",
            ["0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045", 1000000],
        )
        self.assertEqual(len(data), 68)  # 4 + 32 + 32
        # transfer selector: 0xa9059cbb
        self.assertEqual(data[:4].hex(), "a9059cbb")

    def test_encode_balance_of(self):
        data = encode_call_data(
            "balanceOf(address)",
            ["0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"],
        )
        self.assertEqual(len(data), 36)  # 4 + 32
        # balanceOf selector: 0x70a08231
        self.assertEqual(data[:4].hex(), "70a08231")

    def test_encode_no_args(self):
        data = encode_call_data("decimals()", [])
        self.assertEqual(len(data), 4)
        # decimals selector: 0x313ce567
        self.assertEqual(data[:4].hex(), "313ce567")

    def test_decode_uint256(self):
        value = 1000000
        encoded = value.to_bytes(32, "big")
        decoded = decode_return_data(["uint256"], encoded)
        self.assertEqual(decoded[0], value)

    def test_decode_address(self):
        addr = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
        encoded = bytes.fromhex("000000000000000000000000" + addr[2:])
        decoded = decode_return_data(["address"], encoded)
        self.assertEqual(decoded[0].lower(), addr.lower())

    def test_auto_decode_uint256(self):
        encoded = (12345).to_bytes(32, "big")
        result = auto_decode(encoded)
        self.assertEqual(result[0]["type"], "uint256")
        self.assertEqual(result[0]["value"], 12345)

    def test_auto_decode_bool(self):
        encoded = (1).to_bytes(32, "big")
        result = auto_decode(encoded)
        self.assertEqual(result[0]["type"], "bool")
        self.assertTrue(result[0]["value"])


if __name__ == "__main__":
    unittest.main()
