# Evaluation

Run:

```powershell
.\.venv\Scripts\python.exe evaluation\evaluate.py
```

The script compares B1 conventional citation retrieval, B2 verification with bounded retries, and B3 full orchestration with abstention over three seeded report checks: a lipid panel range check, a Prakriti consistency check, and a deliberately unanswerable probe. It exports latency, retrieved passages, claims, abstention, citation coverage, recall@k and precision@k to `evaluation/results.csv`.

The seeded corpus is tiny and synthetic. The exported values are software demonstration measurements, not evidence that one configuration is more accurate or clinically more effective than another.
