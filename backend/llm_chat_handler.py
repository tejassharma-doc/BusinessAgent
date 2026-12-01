"""
Business chat agent powered by Gemma 4 via a LiteLLM proxy (OpenAI-compatible, fronting Vertex AI).
Configuration is read from environment variables with sensible defaults.
"""

import os
import json
import time
import requests
from analytics_top_functions import TopAnalytics


# --- Gemma / LiteLLM (OpenAI-compatible) configuration ---
# All values come from the environment. No secrets are hardcoded here.
OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "https://llm-vclaude.medmode.org/v1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemma-4-26b")
AI_TEMPERATURE = float(os.getenv("AI_TEMPERATURE", "0.7"))
AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "2000"))


class LLMChatHandler:
    def __init__(self, db_session):
        self.db = db_session
        self.analytics = TopAnalytics(db_session)
        self.chat_url = f"{OPENAI_API_BASE.rstrip('/')}/chat/completions"
        self.model = GEMINI_MODEL
        self.headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }

        self.functions = {
            "get_total_revenue": self.analytics.get_total_revenue,
            "get_revenue_by_clinic": self.analytics.get_revenue_by_clinic,
            "get_top_revenue_clinic": self.analytics.get_top_revenue_clinic,
            "get_lowest_revenue_clinic": self.analytics.get_lowest_revenue_clinic,
            "get_total_patients": self.analytics.get_total_patients,
            "get_new_patients": self.analytics.get_new_patients,
            "get_patient_gender_distribution": self.analytics.get_patient_gender_distribution,
            "get_total_appointments": self.analytics.get_total_appointments,
            "get_no_show_rate": self.analytics.get_no_show_rate,
            "get_cancelled_appointments": self.analytics.get_cancelled_appointments,
            "get_collection_rate": self.analytics.get_collection_rate,
            "get_total_consultations": self.analytics.get_total_consultations,
            "get_business_summary": self.analytics.get_business_summary,
        }

    def _chat(self, prompt: str, temperature: float, max_tokens: int, timeout: int,
              max_retries: int = 4) -> str:
        """Call the Gemma chat-completions endpoint and return the message content.

        The upstream Vertex AI model throttles concurrent requests (HTTP 429),
        so retry with exponential backoff on 429 / 5xx responses.
        """
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        last_status = None
        for attempt in range(max_retries):
            response = requests.post(
                self.chat_url, headers=self.headers, json=payload, timeout=timeout
            )
            last_status = response.status_code

            # Retry on throttling / transient server errors
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < max_retries - 1:
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else min(2 ** attempt, 8)
                    print(f"Gemma {response.status_code}, retrying in {delay}s "
                          f"(attempt {attempt + 1}/{max_retries})")
                    time.sleep(delay)
                    continue

            response.raise_for_status()
            choices = response.json().get("choices", [])
            if not choices:
                return ""
            return (choices[0].get("message", {}).get("content") or "").strip()

        # Exhausted retries on 429/5xx
        raise requests.exceptions.HTTPError(f"Gemma request failed after {max_retries} attempts (HTTP {last_status})")

    def query(self, user_message: str) -> str:
        """Process query with Gemma"""

        functions_desc = """Available functions:
1. get_total_revenue - Total revenue across all clinics
2. get_revenue_by_clinic - Revenue per clinic
3. get_top_revenue_clinic - Highest earning clinic
4. get_lowest_revenue_clinic - Lowest earning clinic
5. get_total_patients - Total patient count
6. get_new_patients - New patient count
7. get_patient_gender_distribution - Gender breakdown
8. get_total_appointments - Total appointments
9. get_no_show_rate - No-show percentage
10. get_cancelled_appointments - Cancelled count
11. get_collection_rate - Collection percentage
12. get_total_consultations - Total consultations
13. get_business_summary - Complete overview"""

        prompt = f"""{functions_desc}

User: "{user_message}"

Choose the best function. Respond with ONLY the function name:"""

        try:
            # Get function name from LLM (low temperature for deterministic routing)
            func_name = self._chat(prompt, temperature=0.1, max_tokens=30, timeout=12)

            # Clean function name
            func_name = func_name.replace("()", "").strip()
            for line in func_name.split("\n"):
                line = line.strip()
                if line in self.functions:
                    func_name = line
                    break

            # Validate function exists
            if func_name not in self.functions:
                return """I can help with these queries:
• Revenue (total, by clinic, top/lowest clinic)
• Patients (total, new, gender distribution)
• Appointments (total, no-show rate, cancellations)
• Consultations (total count)
• Collection rate
• Business summary

Try asking: "What is the total revenue?" or "Show me patient demographics" """

            # Execute function
            result = self.functions[func_name]()

            # Format with LLM
            format_prompt = f"""User: "{user_message}"

Data: {json.dumps(result, indent=2)}

Give a natural 2-3 sentence business answer. Use exact numbers with $ and %.

Answer:"""

            answer = self._chat(
                format_prompt,
                temperature=AI_TEMPERATURE,
                max_tokens=AI_MAX_TOKENS,
                timeout=18,
            )
            if answer:
                return answer

            # Fallback: simple formatting
            if isinstance(result, (int, float)):
                return f"**Result:** {result:,.2f}" if result > 1000 else f"**Result:** {result}"
            elif isinstance(result, dict) and "clinic" in result:
                return f"**{result.get('clinic')}** leads with **${result.get('revenue', 0):,.2f}**"
            return str(result)[:300]

        except requests.exceptions.Timeout:
            return "The request is taking too long. Try a simpler question like 'What is the total revenue?'"
        except requests.exceptions.HTTPError as e:
            print(f"Gemma HTTP error: {e}")
            if "429" in str(e):
                return "The AI service is busy right now (rate limited). Please try again in a few seconds."
            return "I'm having trouble connecting to the AI service right now. Please try again."
        except Exception as e:
            print(f"Error: {e}")
            return "An error occurred. Please try asking about revenue, patients, or appointments."
