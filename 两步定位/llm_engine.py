from openai import OpenAI
import json

client = OpenAI(api_key="sk-ukP04qdZNkm6LjIOiYOj5SYMOFXBZPMPkBN4fwvzB5C2STDA",base_url="https://api.yourapi.cn/v1")

def call_llm(prompt):

    resp = client.chat.completions.create(
        model="gpt-5-mini",
        messages=[{
            "role": "user",
            "content": prompt
        }],
        temperature=0
    )

    return resp.choices[0].message.content


def build_unit_prompt(issue, units):

    text = ""

    for i, u in enumerate(units):

        text += f"""
Candidate {i}

File: {u['filename']}
Type: {u['type']}
Name: {u['name']}
Lines: {u['start_line']}-{u['end_line']}

Code:
{u['code']}
"""

    prompt = f"""
You are an expert software debugging engineer.

Bug Report:
{issue}

Candidate Code Units:
{text}

Determine which candidates are most related to the bug.

Return JSON:

{{
"top_candidates":[candidate_ids],
"reason":"..."
}}
"""

    return prompt


def build_line_prompt(issue, unit):

    prompt = f"""
You are an expert Python debugging engineer.

Bug Report:
{issue}

Code Unit:

File: {unit['filename']}
Type: {unit['type']}
Name: {unit['name']}
Lines: {unit['start_line']}-{unit['end_line']}

Code:
{unit['code']}

Identify suspicious buggy lines.

Return JSON:

{{
"buggy_lines":[line_numbers],
"explanation":"..."
}}
"""

    return prompt


def rank_units(issue, units):

    prompt = build_unit_prompt(issue, units)

    result = call_llm(prompt)

    try:
        data = json.loads(result)
        return data["top_candidates"]
    except:
        return [0]


def localize_lines(issue, unit):

    prompt = build_line_prompt(issue, unit)

    result = call_llm(prompt)

    try:
        data = json.loads(result)
        return data["buggy_lines"]
    except:
        return []