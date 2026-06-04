import os
import sys
import json

# Configuration
class Config:
    def __init__(self):
        self.openai_api_key = os.environ.get("OPENAI_API_KEY")
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")
        
        # Add Anthropic API key for client validation
        self.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.anthropic_api_key:
            print("Warning: ANTHROPIC_API_KEY not set. Client API key validation will be disabled.")
        
        self.openai_base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.azure_api_version = os.environ.get("AZURE_API_VERSION")  # For Azure OpenAI
        self.host = os.environ.get("HOST", "0.0.0.0")
        self.port = int(os.environ.get("PORT", "8082"))
        self.log_level = os.environ.get("LOG_LEVEL", "INFO")
        self.max_tokens_limit = int(os.environ.get("MAX_TOKENS_LIMIT", "4096"))
        self.min_tokens_limit = int(os.environ.get("MIN_TOKENS_LIMIT", "100"))
        
        # Dynamic Token Limits settings
        self.dynamic_token_limits = os.environ.get("DYNAMIC_TOKEN_LIMITS", "false").lower() == "true"
        self.safety_margin_tokens = int(os.environ.get("SAFETY_MARGIN_TOKENS", "2000"))
        
        # Connection settings
        self.request_timeout = int(os.environ.get("REQUEST_TIMEOUT", "90"))
        self.max_retries = int(os.environ.get("MAX_RETRIES", "2"))
        
        # Parse MODEL_MAP and DEFAULT_MODEL from models.json file
        models_file_path = os.environ.get("MODEL_MAP_FILE", "models.json")
        try:
            with open(models_file_path, "r", encoding="utf-8") as f:
                models_data = json.load(f)
            if isinstance(models_data, dict):
                # Support both nested {"mappings": {...}} and flat {"claude-x": "gpt-y"} formats
                if "mappings" in models_data:
                    self.default_model = models_data.get("default_model", "gpt-4o")
                    self.model_map = models_data.get("mappings", {})
                else:
                    self.default_model = models_data.pop("default_model", "gpt-4o")
                    self.model_map = models_data
            else:
                print(f"Warning: {models_file_path} must contain a JSON dictionary. Using defaults.")
                self.default_model = "gpt-4o"
                self.model_map = {}
        except FileNotFoundError:
            print(f"Warning: {models_file_path} not found. Using defaults.")
            self.default_model = "gpt-4o"
            self.model_map = {}
        except json.JSONDecodeError as e:
            print(f"Warning: Failed to parse {models_file_path} JSON ({e}). Using defaults.")
            self.default_model = "gpt-4o"
            self.model_map = {}
        
    def validate_api_key(self):
        """Basic API key validation"""
        if not self.openai_api_key:
            return False
        # Basic format check for OpenAI API keys
        if not self.openai_api_key.startswith('sk-'):
            return False
        return True
        
    def validate_client_api_key(self, client_api_key):
        """Validate client's Anthropic API key"""
        # If no ANTHROPIC_API_KEY is set in environment, skip validation
        if not self.anthropic_api_key:
            return True
            
        # Check if the client's API key matches the expected value
        return client_api_key == self.anthropic_api_key
    
    def get_custom_headers(self):
        """Get custom headers from environment variables"""
        custom_headers = {}
        
        # Get all environment variables
        env_vars = dict(os.environ)
        
        # Find CUSTOM_HEADER_* environment variables
        for env_key, env_value in env_vars.items():
            if env_key.startswith('CUSTOM_HEADER_'):
                # Convert CUSTOM_HEADER_KEY to Header-Key
                # Remove 'CUSTOM_HEADER_' prefix and convert to header format
                header_name = env_key[14:]  # Remove 'CUSTOM_HEADER_' prefix
                
                if header_name:  # Make sure it's not empty
                    # Convert underscores to hyphens for HTTP header format
                    header_name = header_name.replace('_', '-')
                    custom_headers[header_name] = env_value
        
        return custom_headers

try:
    config = Config()
    print(f" Configuration loaded: API_KEY={'*' * 20}..., BASE_URL='{config.openai_base_url}'")
except Exception as e:
    print(f"=4 Configuration Error: {e}")
    sys.exit(1)
