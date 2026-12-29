"""Run `python check_setup.py` first. It tells you exactly what is wrong, in plain words."""
import os
import sys

from dotenv import load_dotenv

load_dotenv()
ok = True


def report(good, text):
    global ok
    ok = ok and good
    print(("[ OK ] " if good else "[FAIL] ") + text)


v = sys.version_info
report((3, 10) <= (v.major, v.minor) <= (3, 13), f"Python {v.major}.{v.minor}.{v.micro} "
       "(CrewAI needs 3.10 to 3.13; 3.13 recommended, 3.14 is not supported)")
for module in ("crewai", "google.genai", "mysql.connector", "pypdf", "dotenv", "streamlit", "pydantic"):
    try:
        __import__(module)
        report(True, f"package {module} is installed")
    except Exception as exc:
        report(False, f"package {module} is missing or broken: {exc}  ->  run: pip install -r requirements.txt")

report(os.path.exists(".env"), ".env file exists" if os.path.exists(".env") else
       ".env not found -> copy .env.example to .env and put your MySQL password in it")

try:
    import database
    database.initialize_database()
    with database.get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE()")
        report(True, f"MySQL connection works, database has {cur.fetchone()[0]} tables")
        cur.close()
except Exception as exc:
    report(False, f"MySQL: {exc}\n         Check that MySQL Server is running and MYSQL_PASSWORD in .env is correct.")

use_llm = os.getenv("USE_LLM", "false").strip().lower() in {"1", "true", "yes"}
key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
if not use_llm:
    print("[INFO] USE_LLM=false: offline mode (no Gemini). This is fine for the demo, tests and evaluation.")
elif not key:
    report(False, "USE_LLM=true but no GEMINI_API_KEY in .env")
else:
    try:
        from google import genai
        client = genai.Client(api_key=key)
        names = [m.name.replace("models/", "") for m in client.models.list()
                 if "generateContent" in (m.supported_actions or [])]
        bad = ("image", "tts", "live", "audio", "embedding", "robotics", "computer", "exp", "customtools")
        cands = [n for n in names if "flash" in n and not any(b in n for b in bad)]
        cands.sort(key=lambda n: ("lite" in n, [-ord(c) for c in n]))
        wanted = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").replace("gemini/", "")
        order = ([wanted] if wanted in names else []) + [c for c in cands if c != wanted]
        working = None
        for n in order[:8]:
            try:
                client.models.generate_content(model=n, contents="Reply with the word ok")
                working = n
                break
            except Exception as exc:
                last = exc
        if working:
            report(True, f"Gemini works with model '{working}'")
            if working != wanted:
                print(f"       Put this line in .env:  GEMINI_MODEL={working}")
        else:
            report(False, f"Gemini key listed models but none answered: {str(last)[:300]}")
    except Exception as exc:
        report(False, f"Gemini rejected the key: {str(exc)[:300]}")

print("\nEverything needed is ready." if ok else "\nFix the [FAIL] lines above, then run this check again.")
sys.exit(0 if ok else 1)
