# GPT-Based Interview Question Generator

A Python tool that generates technical interview questions across multiple domains using Google's Gemini API.

## Features

- **Multi-Domain Support**: Generate questions for Python, Data Science, Machine Learning, and Web Development
- **Duplicate Detection**: Persistent deduplication across multiple runs to avoid generating the same questions
- **Smart Domain Mapping**: Handles domain aliases and fuzzy matching (e.g., "py" → "Python", "ML" → "Machine Learning")
- **Offline Mode**: Generate questions locally without API calls using pre-existing patterns
- **Flexible Output**: Save questions to JSON or display in terminal
- **Configurable Generation**: Specify number of questions, output file, and more

## Prerequisites

- Python 3.7 or higher
- Google Gemini API key

## Installation

1. Clone the repository:
```bash
git clone https://github.com/aa-kriti/GPT-based-interview-question.git
cd GPT-based-interview-question
```

2. Install dependencies:
```bash
pip install -r Requirements.txt
```

3. Set up your API key:
```bash
# On Windows (PowerShell)
$env:GEMINI_API_KEY = "your-api-key-here"

# On macOS/Linux
export GEMINI_API_KEY="your-api-key-here"
```

Or pass the API key directly via command line:
```bash
python interview_question_generator.py --api-key "your-api-key-here" --domain python --count 5
```

## Usage

### Basic Usage
Generate 5 Python interview questions:
```bash
python interview_question_generator.py --domain python --count 5
```

### Advanced Usage

Generate 10 Machine Learning questions and save to a file:
```bash
python interview_question_generator.py --domain "machine learning" --count 10 --output ml_questions.json
```

Generate Web Development questions in offline mode:
```bash
python interview_question_generator.py --domain "web development" --count 5 --offline
```

### Available Domains

- **Python** (aliases: `py`, `python3`)
- **Data Science** (aliases: `ds`, `data-science`, `datascience`)
- **Machine Learning** (aliases: `ml`, `machine-learning`, `machinelearning`)
- **Web Development** (aliases: `webdev`, `web-dev`, `web dev`)

### Command-Line Options

```
--domain DOMAIN         The domain for which to generate questions (required)
--count COUNT          Number of questions to generate (default: 5)
--output FILE          Output file path (default: stdout)
--api-key KEY          Gemini API key (or use GEMINI_API_KEY env variable)
--offline              Generate questions locally without API calls
--help                 Show help message
```

## Examples

```bash
# Generate 5 Python questions
python interview_question_generator.py --domain python --count 5

# Generate 10 Data Science questions with custom output
python interview_question_generator.py --domain "data science" --count 10 --output ds_questions.json

# Generate Web Dev questions offline
python interview_question_generator.py --domain webdev --count 3 --offline

# Use fuzzy domain matching
python interview_question_generator.py --domain "Pyton" --count 5  # Corrects to Python
```

## Output Format

Questions are generated in JSON format:

```json
{
  "domain": "Python",
  "questions": [
    {
      "id": 1,
      "question": "What is the difference between a list and a tuple in Python?",
      "difficulty": "Intermediate"
    }
  ]
}
```

## Project Structure

- `interview_question_generator.py` - Main script
- `python_questions.json` - Sample Python interview questions
- `generated_questions_db.json` - Database of previously generated questions
- `Requirements.txt` - Python dependencies

## How It Works

1. **Domain Processing**: Converts user input to canonical domain names using aliases and fuzzy matching
2. **Duplicate Detection**: Checks existing questions in `generated_questions_db.json` to avoid duplicates
3. **Question Generation**: Uses Google's Gemini API to generate relevant questions
4. **Persistent Storage**: Stores all generated questions for future deduplication

## Troubleshooting

### API Key Issues
- Ensure `GEMINI_API_KEY` environment variable is set correctly
- Check that you have a valid Google Gemini API key with proper permissions

### Domain Not Recognized
- Use `--offline` mode for local generation
- Refer to "Available Domains" section for correct domain names and aliases

### Duplicate Questions
- The tool automatically deduplicates based on stored questions
- Clear `generated_questions_db.json` if you want to regenerate all questions

## Requirements

See `Requirements.txt` for dependencies:
- google-genai

## License

This project is open source and available under the MIT License.

## Contributing

Contributions are welcome! Feel free to submit issues and enhancement requests.

## Author

Created as a GPT-based prompt engineering project for generating technical interview questions.
