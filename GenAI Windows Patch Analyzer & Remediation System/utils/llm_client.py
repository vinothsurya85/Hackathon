"""
Local AI Client - Ollama Integration
All LLM calls are made locally, no external APIs
"""
import requests
import json
from typing import Optional, Dict, Any
from config import OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT


class OllamaClient:
    """Client for interacting with local Ollama server"""
    
    def __init__(self, model: str = None, base_url: str = None):
        self.model = model or OLLAMA_MODEL
        self.base_url = base_url or OLLAMA_BASE_URL
        self.timeout = OLLAMA_TIMEOUT
    
    def check_health(self) -> bool:
        """Verify Ollama server is running"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            return response.status_code == 200
        except requests.RequestException:
            return False
    
    def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.1,
        stream: bool = False
    ) -> str:
        """
        Generate response from local LLM
        
        Args:
            prompt: User prompt/input
            system_prompt: Optional system instruction
            temperature: Sampling temperature (lower = more deterministic)
            stream: Whether to stream response (not used in batch mode)
        
        Returns:
            Generated text response
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": 4096
            }
        }
        
        if system_prompt:
            payload["system"] = system_prompt
        
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()
            result = response.json()
            return result.get("response", "").strip()
            
        except requests.RequestException as e:
            return f"⚠️ LLM Error: {str(e)}\n\nPlease ensure Ollama is running:\n```bash\nollama serve\n```"
    
    def generate_structured(
        self, 
        prompt: str, 
        schema_description: str,
        system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate structured JSON output from LLM
        
        Args:
            prompt: Input prompt
            schema_description: Description of expected JSON structure
            system_prompt: System instructions
        
        Returns:
            Parsed dictionary or error dict
        """
        full_prompt = f"""{prompt}

IMPORTANT: Respond with valid JSON only, following this structure:
{schema_description}

Do not include markdown code blocks or explanatory text. Output raw JSON only."""
        
        response_text = self.generate(
            prompt=full_prompt,
            system_prompt=system_prompt,
            temperature=0.0  # Deterministic for structured output
        )
        
        # Parse JSON response
        try:
            # Clean potential markdown wrappers
            cleaned = response_text.strip().removeprefix("```json").removesuffix("```").strip()
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return {"error": "Failed to parse structured response", "raw": response_text}


# Singleton instance
llm_client = OllamaClient()