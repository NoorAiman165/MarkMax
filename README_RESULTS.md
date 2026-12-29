# MarkMax: tested code and experiments

    pip install "crewai>=1.15" mysql-connector-python python-dotenv streamlit pypdf google-genai matplotlib pytest
    python -m pytest -q        # 17 tests
    python experiments.py      # writes results/*.csv (under a minute)
    python figures.py          # writes results/fig*.png
    python llm_experiment.py 15   # needs GEMINI_API_KEY and USE_LLM=true; not yet run

Changes to your code: flow.py (unique assignment names), chatbot.py (log question asks for the total
hours; more phrasings), two tests added to tests/. New files: experiments.py, figures.py,
llm_experiment.py. Copy these into your project; keep your own schema.sql, .env and other files.
