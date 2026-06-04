import unittest
from src.utils.token_counter import estimate_tokens_from_messages, calculate_dynamic_max_tokens

class MockConfig:
    def __init__(self, min_limit, max_limit, dynamic=False, safety_margin=2000):
        self.min_tokens_limit = min_limit
        self.max_tokens_limit = max_limit
        self.dynamic_token_limits = dynamic
        self.safety_margin_tokens = safety_margin

class TestTokenLimits(unittest.TestCase):
    def test_estimate_tokens_from_messages(self):
        class MockMessage:
            def __init__(self, content):
                self.content = content
                
        # Test with string system prompt
        system_str = "You are a helpful AI."
        # 21 chars -> 21 // 4 = 5 tokens
        
        msg1 = MockMessage("Hello") # 5 chars
        msg2 = MockMessage("How are you today?") # 18 chars
        # Total chars = 21 + 5 + 18 = 44 chars
        # 44 // 4 = 11 tokens
        
        tokens = estimate_tokens_from_messages([msg1, msg2], system=system_str)
        self.assertEqual(tokens, 11)
        
        # Empty messages
        self.assertEqual(estimate_tokens_from_messages([]), 1)

    def test_static_limits(self):
        config = MockConfig(min_limit=1024, max_limit=8192, dynamic=False)
        
        # Request smaller than min
        actual = calculate_dynamic_max_tokens(500, 100, "gpt-4o", config)
        self.assertEqual(actual, 1024)
        
        # Request inside range
        actual = calculate_dynamic_max_tokens(4096, 100, "gpt-4o", config)
        self.assertEqual(actual, 4096)
        
        # Request larger than max
        actual = calculate_dynamic_max_tokens(20000, 100, "gpt-4o", config)
        self.assertEqual(actual, 8192)
        
        # Request is None
        actual = calculate_dynamic_max_tokens(None, 100, "gpt-4o", config)
        self.assertEqual(actual, 8192)

    def test_dynamic_limits_small_input(self):
        config = MockConfig(min_limit=1024, max_limit=8192, dynamic=True)
        
        actual = calculate_dynamic_max_tokens(20000, 100, "gpt-4o", config)
        self.assertEqual(actual, 8192)
        
        # Request 4000
        actual = calculate_dynamic_max_tokens(4000, 100, "gpt-4o", config)
        self.assertEqual(actual, 4000)

    def test_dynamic_limits_large_input(self):
        config = MockConfig(min_limit=1024, max_limit=8192, dynamic=True)
        # estimated input is 124,000 tokens
        # available = 128000 - 124000 - 2000 = 2000
        # min(16384, 2000, 8192, 20000) = 2000
        
        actual = calculate_dynamic_max_tokens(20000, 124000, "gpt-4o", config)
        self.assertEqual(actual, 2000)

    def test_dynamic_limits_exceed_context(self):
        config = MockConfig(min_limit=1024, max_limit=8192, dynamic=True)
        # estimated input is 130,000 tokens -> exceeds context window
        
        with self.assertRaisesRegex(ValueError, "Input too long"):
            calculate_dynamic_max_tokens(20000, 130000, "gpt-4o", config)

    def test_dynamic_limits_unknown_model(self):
        config = MockConfig(min_limit=1024, max_limit=8192, dynamic=True)
        
        actual = calculate_dynamic_max_tokens(20000, 100, "unknown-model", config)
        self.assertEqual(actual, 8192)

if __name__ == '__main__':
    unittest.main()
