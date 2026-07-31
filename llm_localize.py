from openai import OpenAI
import json

client = OpenAI(api_key="sk-ukP04qdZNkm6LjIOiYOj5SYMOFXBZPMPkBN4fwvzB5C2STDA",base_url="https://api.yourapi.cn/v1")


def build_prompt(issue, filename, source_code):

    prompt = f"""
You are an expert Python debugging engineer.

Your task is to analyze a bug report and a source file,
then determine whether the bug is located in this file.

If yes, identify:

1. The suspicious function or class
2. The buggy line numbers
3. The reason

Bug Report:
{issue}

File:
{filename}

Source Code:
{source_code}

Return JSON format only:

{{
  "file": "{filename}",
  "relevant": true/false,
  "function": "function_name_or_class",
  "buggy_lines": [line_numbers],
  "reason": "explanation"
}}

If the bug is not related to this file:

{{
  "file": "{filename}",
  "relevant": false
}}
"""

    return prompt


def analyze_file(issue, filename, source_code):

    prompt = build_prompt(issue, filename, source_code)

    response = client.chat.completions.create(
        model="gpt-5-mini",
        messages=[{
            "role": "user",
            "content": prompt
        }],
        temperature=0
    )

    text = response.choices[0].message.content

    try:
        result = json.loads(text)
    except:
        result = {
            "file": filename,
            "relevant": False,
            "error": "json_parse_failed",
            "raw_output": text
        }

    return result