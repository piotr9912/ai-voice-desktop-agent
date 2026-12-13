# Echo · AI Voice Desktop Agent

A Polish-speaking operations analyst can ask for today's settlement report, inspect a spreadsheet, extract PDF evidence or open VS Code. Echo turns a short recording into an editable command, then shows the proposed action and waits for an explicit decision.

[Windows guide in Polish](START_PL.md) · [Routing and approval](voice/agent.py) · [MCP tool](voice/tools.py) · [Tests](tests/test_echo.py)

## Run

On Windows 11 with 64-bit Python 3.12–3.14 run `.\start_windows.bat` in PowerShell. Use `.\start_windows.bat text` to skip speech setup. Echo 1.1 opens a browser tab on a free loopback port. If needed, copy the exact URL printed by the launcher. Each launch has its own address. Edge and Chrome are the recommended browsers. The first run creates three synthetic files under demo. To use another flat directory set ECHO_FOLDER to its absolute path before startup. Use trusted test data only.

For Linux development run the following from the repository root. The VS Code launcher is Windows-only.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r speech.txt
python -m voice.speech
python -m unittest discover -v
python -m uvicorn voice.app:app --host 127.0.0.1 --port 8011 --no-access-log
```

The first speech setup downloads [Whisper base Q5_1](https://huggingface.co/ggerganov/whisper.cpp) (~60 MB) from a pinned revision and verifies SHA-256. Inference uses pywhispercpp on CPU. There is no paid API or GPU requirement. The model and generated files are excluded from Git.

## Demo for a customer

1. Click the microphone, say **Przygotuj raport z dzisiejszych transakcji**, and click again. Check the editable transcription. The button stops automatically after 15 seconds.
2. Select **Pokaż plan**. Verify the filename and local date. Choose **Zatwierdź i wykonaj**. On the day the demo was created, the five trades include EUR 1,200.00 settled and USD 890.00 failed. Currency groups remain separate. Download the text result.
3. Propose another analysis and cancel it. Change a file after planning to demonstrate stale input rejection. To refresh the demo on another day, stop the app and rename the demo folder before restarting.
4. Ask how often users correct a transcript or reject a proposed action. Measure those rates and time to verified report in a supervised pilot. Synthetic command trials alone cannot establish accuracy for real speakers.

| Polish example | Scope |
|---|---|
| Znajdź ostatni raport | Latest modification time among supported filenames containing raport or report |
| Przeanalizuj arkusz Excel | First sheet, 5,000 data rows and 60 columns maximum. Numeric counts and sums, empty cells and formula counts. Sums suppressed when currency or waluta contains multiple values |
| Podsumuj dokument PDF | First three sentences of a text extract, up to 1,100 characters per page from the first five pages. No OCR |
| Przygotuj raport z dzisiejszych transakcji | Up to 10,000 rows, UTF-8 comma-separated CSV, decimal arithmetic by currency and status |
| Otwórz Visual Studio Code | Fixed Code.exe install locations, new window with extensions disabled, no shell or user arguments |

CSV header and illustrative record:

```csv
id,date,currency,amount,status
TR-101,2026-12-13,EUR,1250.00,SETTLED
```

Use unique IDs, ISO dates, uppercase three-letter currencies, at most two fractional digits and SETTLED, PENDING or FAILED. Invalid rows reject the report. The chosen date comes from the machine at planning time.

## Execution boundaries

- **Audio** travels from the browser to the loopback API as signed 16-bit mono PCM at 16 kHz. Echo does not save recordings or transcripts. The recognition prompt includes the five examples. Recognition can drop negations or invent words. Always check the action and target.
- **Planning** uses a fixed Polish grammar. The server lists filenames at startup of the UI and reads selected bytes for a SHA-256 snapshot during planning. A random single-use token expires after 120 seconds. Approval consumes the token, including on failure. A changed input requires a new plan.
- **MCP** runs a local stdio subprocess for approved CSV, XLSX and PDF tasks. The tool checks the digest again before parsing. It has no application launch or write operation. Run `python -m voice.tools` to connect a separate MCP client. Direct MCP access is read-only and outside the browser approval flow.
- **Optional LLM** uses an already installed local Ollama model named in ECHO_MODEL. With PDF consent the app sends only the extracted page snippets and summary prompt to 127.0.0.1:11434. Verify the draft against the displayed sources. Model text is never used for routing. Service failure falls back to excerpts.
- **Limits** include one local user, one server process, no authentication, no recursive search, a 5 MB input cap and no sandbox for untrusted parsers. The browser request key and origin checks do not protect against local processes. Keep the service on loopback. Use a dedicated test folder with trusted documents. Do not expose it on a network.

## REST and tests

GET /api/info provides the local request key and file inventory. Supply X-Echo-Key on POST. POST /api/speech returns editable text. POST /api/plan accepts text, optional name and optional ai boolean. POST /api/confirm accepts only token and approve. A browser download is a separate user action.

Unit and integration tests exercise the real MCP subprocess, CSV controls, cancellation, expiry, replay, changed files and negative commands. Tests mock VS Code launch and Ollama failure. CI installs dependencies and loads the speech model on Windows and Ubuntu. Native microphone permissions and live model quality require separate manual testing.
