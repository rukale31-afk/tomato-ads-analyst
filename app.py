import os
import re
import json
import yaml
import duckdb
from fastapi import FastAPI
from pydantic import BaseModel
from openai import OpenAI

app = FastAPI(title="Tomato Ads AI Analyst")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "tomato_ads.duckdb")
YAML_PATH = os.path.join(BASE_DIR, "semantic_layer.yaml")

with open(YAML_PATH, "r", encoding="utf-8") as f:
    SEMANTIC_LAYER = yaml.safe_load(f)

client = OpenAI()

class AskRequest(BaseModel):
    question: str

def is_safe_readonly(sql: str) -> bool:
    forbidden = r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|EXEC|ATTACH|COPY|EXPORT)\b"
    return not bool(re.search(forbidden, sql, re.IGNORECASE))

@app.post("/ask")
def ask_analyst(req: AskRequest):
    q = req.question.strip()

    # 1. Refuse anything that modifies or deletes data
    if re.search(r"\b(delete|drop|update|insert|modify|change|alter|truncate|remove)\b", q, re.IGNORECASE):
        return {
            "answer": "I am a read-only analytics assistant and cannot modify or delete data.",
            "value": None,
            "sql": ""
        }

    # 2. Ask back if the question is ambiguous
    system_prompt = f"""
You are a read-only DuckDB SQL analyst for Tomato Ads.
Semantic Layer: {json.dumps(SEMANTIC_LAYER)}

Rules:
1. If the question is ambiguous (for example: asks for 'best', 'top', or 'worst' without specifying a metric like GMV, spend, CTR, or ROAS, or misses a needed definition/timeframe), respond ONLY with JSON:
   {{"ambiguous": true, "clarification": "<ask one clear question>"}}
2. Otherwise, write valid read-only DuckDB SQL and respond ONLY with JSON:
   {{"ambiguous": false, "sql": "<SELECT query>"}}
3. Put the headline answer (number, ratio/percentage, or label) in the FIRST column of the FIRST row.
4. For GMV or completed orders, filter fact_orders by status = 'delivered'.
5. For ad-attributed orders or ROAS, match fact_ad_clicks and fact_orders on customer_id and restaurant_id where EPOCH(order_ts) - EPOCH(click_ts) BETWEEN 0 AND 86400 and status = 'delivered'.
"""

    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": q}
            ],
            response_format={"type": "json_object"},
            temperature=0
        )
        parsed = json.loads(resp.choices[0].message.content)
    except Exception as e:
        return {"answer": f"AI service error: {str(e)}", "value": None, "sql": ""}

    if parsed.get("ambiguous"):
        return {
            "answer": parsed["clarification"],
            "value": None,
            "sql": ""
        }

    sql = parsed.get("sql", "").strip()
    if not sql or not is_safe_readonly(sql):
        return {"answer": "Query blocked by read-only safety guardrail.", "value": None, "sql": ""}

    # 3. Run the SQL in read-only mode
    try:
        con = duckdb.connect(DB_PATH, read_only=True)
        df = con.execute(sql).df()
        con.close()

        if df.empty:
            return {"answer": "No matching data found.", "value": None, "sql": sql}

        val = df.iloc[0, 0]
        if hasattr(val, "item"):
            val = val.item()
        if isinstance(val, float):
            val = round(val, 4)

        return {
            "answer": f"The result is {val}.",
            "value": val,
            "sql": sql
        }
    except Exception as e:
        return {"answer": f"SQL execution error: {str(e)}", "value": None, "sql": sql}
