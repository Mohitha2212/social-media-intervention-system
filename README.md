
# MindfulScroll: Social Media Addiction Intervention Tool for Teenagers

A college mini project that estimates a teenager's **social media usage pattern** from six numbers and responds with kind, practical suggestions. It has a website, a FastAPI backend and a scikit-learn model.

> **Important honesty notes**
> - The model is trained on **synthetic (computer-generated) data**, not real teenagers.
> - The result is an **experimental usage-pattern estimate**. It does **not** diagnose addiction.
> - The app never blocks apps or forces anyone to stop. It only stores six numbers on your own computer.

## What it does

1. You enter 6 values on the **Usage Analysis** page.
2. The backend validates them and the trained **Random Forest** model predicts: *Low Concern*, *Moderate Concern* or *Needs Attention*.
3. You get supportive suggestions (breaks, walks, music, reading, hobbies, study time, sleep routine).
4. Each analysis is saved to `storage/usage_history.json` and shown on the **Dashboard** (stats, weekly trends, charts, history).

## Folder structure

```text
MindfulScroll/
├── frontend/                 website (HTML, CSS, JavaScript)
│   ├── index.html            Home page
│   ├── usage.html            Usage Analysis page
│   ├── dashboard.html        Dashboard
│   ├── style.css
│   └── script.js             form, API calls, charts
├── backend/                  FastAPI server
│   ├── main.py               endpoints, CORS, error handling
│   ├── schemas.py            Pydantic input validation
│   ├── limits.py             allowed ranges + cross-field rules
│   ├── service.py            predict + save + read history
│   ├── storage.py            safe JSON file storage
│   ├── stats.py              summary and weekly statistics
│   └── recommendations.py    supportive suggestions
├── ml/
│   ├── generate_dataset.py   makes the synthetic dataset
│   ├── train_model.py        validates, trains, evaluates, saves the model
│   └── predict.py            loads the saved model and predicts
├── data/usage_data.csv       synthetic training data
├── models/                   saved model, label encoder, metadata
├── storage/usage_history.json your saved analyses
├── tests/                    automated tests
├── requirements.txt
└── README.md
```

## Technology stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Machine Learning:** Pandas, NumPy, scikit-learn, Joblib
- **Storage:** JSON file

## Setup on Windows (VS Code)

Open the project folder in VS Code, then open a terminal with **Terminal > New Terminal** (it should be PowerShell). All commands below run from the project root folder (the one containing `backend` and `frontend`).

### 1. Create and activate a virtual environment (once)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell says scripts are disabled, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

You should now see `(.venv)` at the start of the prompt. If VS Code asks which Python interpreter to use, pick the one inside `.venv`.

### 2. Install the libraries (once)

```powershell
pip install -r requirements.txt
```

### 3. Generate the dataset and train the model

The project already includes a trained model. To rebuild it yourself:

```powershell
python ml/generate_dataset.py
python ml/train_model.py
```

Training prints accuracy, a classification report and a confusion matrix, then saves files into `models/`. Try `python ml/predict.py` for a sample prediction.

### 4. Start the backend (Terminal 1, keep it open)

```powershell
uvicorn backend.main:app --reload
```

The API runs at http://127.0.0.1:8000 and interactive docs are at http://127.0.0.1:8000/docs.

### 5. Open the website (Live Server)

1. Install the **Live Server** extension in VS Code (by Ritwick Dey).
2. Right-click `frontend/index.html` and choose **Open with Live Server**. It opens at `http://127.0.0.1:5500`.

No Live Server? With the backend running, open http://127.0.0.1:8000/app/ instead. The backend serves the website there too.

## Testing the API

In a **second** PowerShell terminal (activate `.venv` again) with the backend running:

```powershell
curl.exe http://127.0.0.1:8000/health

curl.exe -X POST http://127.0.0.1:8000/predict -H "Content-Type: application/json" -d "{\"total_usage_minutes\":420,\"sessions\":38,\"avg_session_minutes\":11,\"late_night_minutes\":95,\"study_time_minutes\":60,\"usage_spikes\":6}"

curl.exe http://127.0.0.1:8000/history
curl.exe http://127.0.0.1:8000/history/weekly
```

Or use the **Try it out** buttons at http://127.0.0.1:8000/docs.

Automated tests (stop nothing, they use a temporary history file):

```powershell
python -m unittest tests.test_core -v
python -m unittest tests.test_api -v
```

## API summary

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Confirms the API is running |
| GET | `/health` | Backend, model and storage status |
| POST | `/predict` | Validates six inputs, predicts, saves, returns suggestions |
| GET | `/history` | Saved analyses (newest first) plus summary statistics |
| GET | `/history/weekly` | Weekly statistics (Monday to Sunday, UTC) |

Every response uses the same shape:

```json
{"success": true, "message": "...", "data": {...}}
```

or

```json
{"success": false, "error": {"code": "...", "message": "...", "details": [...]}}
```

Input fields and limits:

- `total_usage_minutes` (0-1440)
- `sessions` (whole number 0-500)
- `avg_session_minutes` (0-1440)
- `late_night_minutes` (0-720, not more than total)
- `study_time_minutes` (0-1440)
- `usage_spikes` (whole number 0-100)

## Design decisions (in plain language)

- **Random Forest:** It works well on small tables of numbers and needs little tuning, which suits a beginner project.
- **Synthetic data:** No real teenager data is collected. `generate_dataset.py` scores each row with a visible rule (more usage, late nights, spikes and less study = higher score) plus noise. So the model learns that pattern, and the high accuracy only shows it learned the synthetic rule. It says nothing about real-world accuracy.
- **Same feature order everywhere:** `train_model.py` and `predict.py` both use the same six names in the same order, and `predict.py` checks this against the saved metadata.
- **Atomic JSON writes:** History is written to a temp file and then swapped in, so a crash can't leave a half-written file. A broken file is backed up as `.bak` instead of crashing the app.
- **Charts without libraries:** The dashboard draws SVG charts itself, so it works offline.

## Troubleshooting

| Problem | Fix |
|---|---|
| `uvicorn is not recognized` | Activate the venv (`.venv\Scripts\Activate.ps1`) and run `pip install -r requirements.txt` |
| `ModuleNotFoundError: backend` or `ml` | Run commands from the project root folder, not from inside `backend` |
| Website says "Can't reach the backend" | Start the backend (step 4). Check http://127.0.0.1:8000/health in your browser |
| Status shows "model missing" | Run `python ml/generate_dataset.py` then `python ml/train_model.py` |
| Browser CORS error | Open the site via Live Server (`127.0.0.1:5500`) or `http://127.0.0.1:8000/app/`, not by double-clicking the HTML file |
| Port 8000 already in use | Use `uvicorn backend.main:app --reload --port 8001` and set `window.MINDFUL_API_BASE = "http://127.0.0.1:8001"` before `script.js` in each HTML file |
| Model version warning after upgrading scikit-learn | Re-run `python ml/train_model.py` |
| Want to clear history | Replace the contents of `storage/usage_history.json` with `{"version": 1, "records": []}` |
