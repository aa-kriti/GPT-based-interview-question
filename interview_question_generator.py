"""
C8: GPT-Based Interview Question Generator
--------------------------------------------------------------------
Generates technical interview questions for four domains using
Google's Gemini API, with built-in handling for:
    - Duplicate questions (persistent dedup store across runs)
    - Incorrect domain mapping (alias + fuzzy matching to a canonical domain)

Setup
    pip install google-genai
    set GEMINI_API_KEY environment variable (or pass --api-key)

Usage
    python interview_question_generator.py --domain python --count 5
    python interview_question_generator.py --domain "ML" --count 10 --output questions.json
    python interview_question_generator.py --domain "web dev" --count 5 --offline
"""

import argparse
import json
import os
import random
import re
import sys
import time
from difflib import get_close_matches

try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


# ----------------------------------------------------------------------
# 1. Domain configuration & mapping  (handles "incorrect domain mapping")
# ----------------------------------------------------------------------

VALID_DOMAINS = ["Python", "Data Science", "Machine Learning", "Web Development"]

DOMAIN_ALIASES = {
    "py": "Python",
    "python3": "Python",
    "ds": "Data Science",
    "data-science": "Data Science",
    "datascience": "Data Science",
    "ml": "Machine Learning",
    "machinelearning": "Machine Learning",
    "machine-learning": "Machine Learning",
    "webdev": "Web Development",
    "web-development": "Web Development",
    "web dev": "Web Development",
    "frontend": "Web Development",
    "backend": "Web Development",
}


def _build_domain_lookup():
    lookup = {d.lower(): d for d in VALID_DOMAINS}
    lookup.update(DOMAIN_ALIASES)
    return lookup


DOMAIN_LOOKUP = _build_domain_lookup()


def normalize_domain(raw_domain: str) -> str:
    """Maps loose/incorrect user input to one of the four valid domains."""
    cleaned = raw_domain.strip().lower()

    if cleaned in DOMAIN_LOOKUP:
        return DOMAIN_LOOKUP[cleaned]

    matches = get_close_matches(cleaned, DOMAIN_LOOKUP.keys(), n=1, cutoff=0.6)
    if matches:
        return DOMAIN_LOOKUP[matches[0]]

    raise ValueError(
        f"Could not map '{raw_domain}' to a supported domain. "
        f"Supported domains: {', '.join(VALID_DOMAINS)}"
    )


# ----------------------------------------------------------------------
# 2. Duplicate handling (persistent across runs)
# ----------------------------------------------------------------------

DB_PATH = "generated_questions_db.json"


def _normalize_question(q: str) -> str:
    q = q.strip().lower()
    q = re.sub(r"[^\w\s]", "", q)
    q = re.sub(r"\s+", " ", q)
    return q


def load_seen_questions() -> set:
    if os.path.exists(DB_PATH):
        with open(DB_PATH, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_seen_questions(seen: set) -> None:
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(sorted(seen), f, indent=2)


# ----------------------------------------------------------------------
# 3. Gemini-powered generation
# ----------------------------------------------------------------------

def configure_gemini(api_key: str = None):
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise EnvironmentError(
            "No Gemini API key found. Set GEMINI_API_KEY env var or pass --api-key."
        )
    return genai.Client(api_key=key)


GEMINI_MODEL = "gemini-2.5-flash"


RETRYABLE_ERROR_SIGNALS = ["503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "overloaded", "high demand"]


def _is_retryable(error: Exception) -> bool:
    msg = str(error)
    return any(signal in msg for signal in RETRYABLE_ERROR_SIGNALS)


def _call_gemini_with_retry(client, prompt: str, retries: int = 3, base_delay: float = 2.0):
    """Calls Gemini, retrying with exponential backoff on transient overload/rate-limit errors."""
    last_error = None
    for attempt in range(retries):
        try:
            return client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        except Exception as e:
            last_error = e
            if not _is_retryable(e) or attempt == retries - 1:
                raise
            delay = base_delay * (2 ** attempt)
            print(
                f"Model temporarily unavailable, retrying in {delay:.0f}s "
                f"(attempt {attempt + 1}/{retries})...",
                file=sys.stderr,
            )
            time.sleep(delay)
    raise last_error


def generate_questions_from_api(client, domain: str, count: int, seen: set, max_attempts: int = 3):
    """Calls Gemini for `count` unique questions, retrying if duplicates come back."""
    collected = []
    attempts = 0

    while len(collected) < count and attempts < max_attempts:
        attempts += 1
        needed = count - len(collected)
        prompt = (
            f"Generate {needed + 2} unique technical interview questions for the "
            f"domain '{domain}'.\n"
            f"Rules:\n"
            f"- Each question must be ONE short sentence, like 'Explain overfitting in Machine Learning.'\n"
            f"- No multi-part questions, no 'and provide an example', no follow-up asks.\n"
            f"- Maximum 15 words per question.\n"
            f"Return ONLY a JSON array of strings, no markdown, no numbering, no commentary. "
            f"Example: [\"question 1\", \"question 2\"]"
        )
        try:
            response = _call_gemini_with_retry(client, prompt)
        except Exception:
            # Transient errors exhausted their retries; let the caller's
            # except block handle the offline fallback.
            raise

        text = response.text.strip()
        text = re.sub(r"^```json|```$", "", text, flags=re.MULTILINE).strip()

        try:
            raw_questions = json.loads(text)
        except json.JSONDecodeError:
            raw_questions = [
                line.strip("-•1234567890. ") for line in text.splitlines() if line.strip()
            ]

        for q in raw_questions:
            q = q.strip()
            word_count = len(q.split())
            if word_count > 20:
                continue  # too long / likely multi-part, skip and let it retry
            norm = _normalize_question(q)
            if norm and norm not in seen:
                seen.add(norm)
                collected.append(q)
            if len(collected) == count:
                break

    return collected[:count]


# ----------------------------------------------------------------------
# 4. Offline fallback bank (used if no API key / API call fails)
# ----------------------------------------------------------------------

FALLBACK_BANK = {
    "Python": [
        "Explain the difference between a list and a tuple in Python.",
        "What are Python decorators and how do they work?",
        "How does Python's garbage collection work?",
        "What is the difference between a deep copy and a shallow copy?",
        "Explain Python's Global Interpreter Lock (GIL).",
        "What is the difference between a list comprehension and a generator expression?",
        "How do *args and **kwargs work in Python?",
        "What is the difference between @staticmethod and @classmethod?",
        "Explain how Python's memory management works.",
        "What are Python context managers and how does the `with` statement use them?",
        "What is the difference between is and == in Python?",
        "Explain the concept of duck typing in Python.",
        "What is a Python generator and why use one over a list?",
        "How does exception handling work with try/except/else/finally?",
        "What is the difference between mutable and immutable data types in Python?",
        "Explain how Python resolves the Method Resolution Order (MRO) in multiple inheritance.",
        "What are Python's magic/dunder methods, and give an example?",
        "How would you optimize a slow Python function?",
        "What is the difference between multiprocessing and multithreading in Python?",
        "Explain how Python's `__init__` and `__new__` methods differ.",
        "What is monkey patching in Python?",
        "How do you handle circular imports in Python?",
        "What is the purpose of virtual environments in Python?",
        "Explain lambda functions and when you'd use one.",
        "What's the difference between `==` and `is` when comparing strings?",
    ],
    "Data Science": [
        "What is the difference between supervised and unsupervised learning?",
        "Explain the bias-variance tradeoff.",
        "What is the purpose of feature scaling?",
        "How do you handle missing data in a dataset?",
        "What is the difference between correlation and causation?",
        "Explain the difference between Type I and Type II errors.",
        "What is the Central Limit Theorem and why does it matter?",
        "How would you detect and handle outliers in a dataset?",
        "What is the difference between a population and a sample?",
        "Explain what p-value means in hypothesis testing.",
        "What is multicollinearity and why is it a problem?",
        "How do you choose between mean, median, and mode for imputing missing values?",
        "What is the difference between long-format and wide-format data?",
        "Explain the difference between a histogram and a box plot.",
        "What is A/B testing and how would you design one?",
        "How do you measure the skewness of a distribution?",
        "What is the difference between parametric and non-parametric tests?",
        "Explain what data leakage is and how to prevent it.",
        "What is the purpose of exploratory data analysis (EDA)?",
        "How would you handle imbalanced classes in a dataset?",
        "What is the difference between normalization and standardization?",
        "Explain what a confidence interval represents.",
        "What is the curse of dimensionality?",
        "How do you evaluate whether a dataset is representative of the population?",
        "What is the difference between a left join and an inner join in SQL?",
    ],
    "Machine Learning": [
        "Explain overfitting in Machine Learning.",
        "What is regularization and why is it used?",
        "Explain the difference between bagging and boosting.",
        "What is cross-validation and why is it important?",
        "Describe the confusion matrix and its components.",
        "What is the difference between L1 and L2 regularization?",
        "Explain how a decision tree decides where to split.",
        "What is the difference between precision and recall?",
        "How does gradient descent work?",
        "What is the difference between a generative and a discriminative model?",
        "Explain the concept of ensemble learning.",
        "What is the vanishing gradient problem and how is it mitigated?",
        "How does the k-nearest neighbors algorithm work?",
        "What is the difference between batch, mini-batch, and stochastic gradient descent?",
        "Explain how a support vector machine finds the optimal boundary.",
        "What is the difference between bagging and random forests?",
        "How would you choose the number of clusters in k-means?",
        "What is transfer learning and when would you use it?",
        "Explain the difference between a loss function and a cost function.",
        "What is the ROC curve and what does AUC represent?",
        "How does backpropagation work in a neural network?",
        "What is the difference between hyperparameters and model parameters?",
        "Explain the exploration-exploitation tradeoff in reinforcement learning.",
        "What is early stopping and why is it used?",
        "How would you handle a model that performs well on training data but poorly on test data?",
    ],
    "Web Development": [
        "What is the difference between REST and GraphQL?",
        "Explain the concept of CORS.",
        "What is the virtual DOM in React?",
        "Describe the difference between localStorage and sessionStorage.",
        "What is the purpose of a CDN?",
        "What is the difference between synchronous and asynchronous JavaScript?",
        "Explain how the event loop works in JavaScript.",
        "What is the difference between == and === in JavaScript?",
        "What are HTTP status codes, and what does a 404 vs 500 mean?",
        "Explain the difference between server-side rendering and client-side rendering.",
        "What is a Promise in JavaScript and how does it differ from a callback?",
        "What is the box model in CSS?",
        "Explain the difference between cookies, sessions, and tokens for authentication.",
        "What is the difference between a GET and a POST request?",
        "How does the browser's rendering pipeline work (DOM, CSSOM, render tree)?",
        "What is the purpose of webpack or a module bundler?",
        "Explain the difference between responsive design and adaptive design.",
        "What is a single-page application (SPA) and what are its tradeoffs?",
        "How does JWT-based authentication work?",
        "What is the difference between npm and yarn?",
        "Explain what middleware does in an Express.js application.",
        "What is the difference between flexbox and CSS grid?",
        "How would you optimize a website's load time?",
        "What is the difference between progressive enhancement and graceful degradation?",
        "Explain how WebSockets differ from traditional HTTP requests.",
    ],
}


def generate_questions_offline(domain: str, count: int, seen: set):
    pool = FALLBACK_BANK.get(domain, [])[:]
    random.shuffle(pool)  # different order/selection each run
    collected = []
    for q in pool:
        norm = _normalize_question(q)
        if norm not in seen:
            seen.add(norm)
            collected.append(q)
        if len(collected) == count:
            break
    return collected


# ----------------------------------------------------------------------
# 5. CLI entry point
# ----------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="GPT-Based Interview Question Generator")
    parser.add_argument("--domain", required=True,
                         help="Technical domain (python, data science, ml, web dev, etc.)")
    parser.add_argument("--count", type=int, default=5, help="Number of questions to generate")
    parser.add_argument("--output", default=None, help="Path to save output JSON")
    parser.add_argument("--api-key", default=None, help="Gemini API key (overrides env var)")
    parser.add_argument("--offline", action="store_true",
                         help="Use the offline fallback bank instead of calling the API")
    parser.add_argument("--reset", action="store_true",
                         help="Clear the duplicate-tracking history before generating")
    args = parser.parse_args()

    if args.reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    try:
        domain = normalize_domain(args.domain)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    seen = load_seen_questions()

    if args.offline or not GEMINI_AVAILABLE:
        if not args.offline:
            print("google-genai not installed; falling back to offline mode.", file=sys.stderr)
        questions = generate_questions_offline(domain, args.count, seen)
    else:
        try:
            client = configure_gemini(args.api_key)
            questions = generate_questions_from_api(client, domain, args.count, seen)
        except Exception as e:
            print(f"API generation failed ({e}); falling back to offline bank.", file=sys.stderr)
            questions = generate_questions_offline(domain, args.count, seen)

    save_seen_questions(seen)

    output_data = [{"question": q} for q in questions]
    output_json = json.dumps(output_data, indent=2)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output_json)
        print(f"Saved {len(output_data)} questions to {args.output}")
    else:
        print(output_json)


if __name__ == "__main__":
    main()