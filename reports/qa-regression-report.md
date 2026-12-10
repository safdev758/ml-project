# Sucèdre Functional Bug Reproduction and Verification

The full functional test found eight bugs in the visit form, recommendation handling, treatment and review responses, training schedule, and account management. The steps below describe how to observe each bug on the original version and verify its fix. All examples use synthetic patients and a disposable SQLite database.

## Test setup

Run the original and fixed versions from separate checkouts. Build the frontend for the version being demonstrated so the browser and API use the same code. Use a fresh database for each demonstration, especially the invalid-schedule and last-administrator cases.

```powershell
$testRoot = Join-Path $env:TEMP ("sucedre-qa-" + [guid]::NewGuid().ToString("N"))
$env:SUCEDRE_DATA = Join-Path $testRoot "data"
$env:SUCEDRE_SESSIONS = Join-Path $testRoot "sessions"
.\.venv\Scripts\python.exe -m uvicorn app.backend.main:app --host 127.0.0.1 --port 8015
```

Open `http://127.0.0.1:8015` and sign in as `admin@sucedre.local`. For API cases, use `http://127.0.0.1:8015/docs` to send requests and inspect the status and JSON. The examples use BMI 29 as a synthetic input that makes the test repeatable.

## 1. Lab values carried into another patient's visit

1. Create **QA-A** and **QA-B** under **Patients**. Leave QA-B without visits.
2. Start a visit for QA-A, enter **BMI 29** and **creatinine 1**, then select **Show result**. That saves the visit result to QA-A's history.
3. Return to QA-A's patient record and open **New visit**. Check that the form pre-fills QA-A's last measurements.
4. In the same form, change **Patient** to QA-B.

**Original behavior.** QA-B appeared as the selected patient while QA-A's measurements remained in the inputs. A patient without past visits took no branch that reset the form.

**Fixed behavior.** Changing patients clears the visit result, treatment selection, note, and measurements. The form loads history for the selected patient and ignores late responses from earlier selections. QA-B's empty form keeps **Show result** disabled. [Visit form](../app/frontend/src/pages/NewVisit.jsx)

## 2. Blocking every class re-enabled treatment suggestions

1. In **Settings → Drug classes**, turn off **Can be suggested** for all seven classes.
2. Start a synthetic visit with BMI 29 and select **Show result**.
3. To reproduce the other path, re-enable the classes and create one active test rule for each class in **Settings → Safety rules**. Select `bmi` as the value, `==` as the operator, and `29` as the threshold. Enter a test message, then repeat the visit once all seven rules are saved.

**Original behavior.** Both variants produced a suggested class. The fallback replaced the all-blocked mask with seven allowed values and discarded the reasons.

**Fixed behavior.** The API returns `suggested: null`, seven blocked values in `allowed`, and the reason for every blocked class. The page shows **No recommendation available** and records the visit result in the patient history. [Rule evaluation](../src/rl/safety.py) · [Prediction](../app/backend/ml.py) · [Visit form](../app/frontend/src/pages/NewVisit.jsx)

## 3. Empty measurements still produced a prediction

1. Create a patient with no previous visits and open **New visit**.
2. Leave every lab value and body measurement blank. Optionally enter an age at diagnosis or select **Injects insulin**.
3. On the original version, select **Show result**. For a direct API comparison, send `POST /api/visits` with the patient's ID and an empty `inputs` object.

**Original behavior.** The API returned HTTP 200, persisted the visit, and returned a suggested class based on imputed values.

**Fixed behavior.** The UI requires at least one lab value or body measurement. The API returns HTTP 422 for a blank measurement set on both create and update, before writing the visit. This verifies minimum input presence. [Visit validation](../app/backend/main.py) · [Visit form](../app/frontend/src/pages/NewVisit.jsx)

## 4. Invalid schedules persisted and broke startup

1. Read `GET /api/settings` and note the current hour and minute.
2. Send `PATCH /api/settings` with `{"schedule_hour": 99, "schedule_minute": 7}`.
3. Read settings again, then stop and restart this disposable server with the same test database.

**Original behavior.** The PATCH returned HTTP 500, the following GET showed hour `99`, and the server failed to start on restart. The API committed the settings before the scheduler parsed the invalid hour.

**Fixed behavior.** The PATCH returns HTTP 422 and preserves both existing values. Starting the fixed version with an already-invalid legacy hour uses the default hour of 02 and preserves a valid stored minute. The same validation rejects out-of-range minutes and invalid training thresholds. [Settings endpoint](../app/backend/main.py) · [Settings validation and scheduling](../app/backend/sessions.py)

## 5. The final active administrator could disable their own account

1. Start with the fresh database, where `admin@sucedre.local` is the sole active administrator.
2. Open **Settings → Doctors**, edit the administrator, turn **Can sign in** off, and save.
3. Sign out and attempt to sign in again. For the API comparison, send `PATCH /api/doctors/{id}` with the same account details and `"active": false`.

**Original behavior.** The update returned HTTP 200 and the next sign-in returned HTTP 401. The delete handler had an administrator guard, while the edit handler had none.

**Fixed behavior.** Disabling, demoting, or deleting the final active administrator returns HTTP 400 and leaves the account usable. If another active administrator exists, these actions remain available. [Doctor account endpoints](../app/backend/main.py)

## 6. Skipped training runs reset the new-mark count

1. Keep the default training minimum of 20, add a synthetic visit and treatment, and mark it once in **Reviews**.
2. Confirm that Today shows one new mark. Select **Learning → Run session now**.
3. Wait for the skipped result, then reopen **Today** or read `GET /api/today`. Run the session a second time.

**Original behavior.** The skipped run moved the cutoff forward. Today showed zero new marks after the skip, and the second run counted zero.

**Fixed behavior.** Both runs skip and report one pending mark. The dashboard and trainer use the same cutoff from the last evaluated session. A skipped or failed run leaves pending feedback available for the next evaluation. [Pending feedback and session runner](../app/backend/sessions.py)

## 7. A treatment save returned a stale response

1. Create a visit with BMI 29 and note its ID and the suggested drug key.
2. Send `POST /api/treatments` with that `visit_id`, the `drug` key, and an optional `note`.
3. Compare the response's `treatment` field with `GET /api/visits/{id}`.

**Original behavior.** The write returned HTTP 200 and `treatment: null`. The follow-up GET included the saved treatment. The response used an ORM relationship that had already been loaded as empty.

**Fixed behavior.** The POST returns the saved treatment and its ID immediately, matching the follow-up GET. [Treatment creation](../app/backend/main.py)

## 8. A new review mark returned a stale response

1. Use an unreviewed treatment and obtain its ID from `GET /api/visits/{id}`.
2. Send `POST /api/feedback` with that `treatment_id`, `reward: 1`, and `comment: "Synthetic review"`.
3. Compare the response's `feedback` field with a fresh visit GET.

**Original behavior.** The write returned HTTP 200 and `feedback: null`. The follow-up GET included the saved review. The response had the same stale relationship issue as treatment creation.

**Fixed behavior.** The POST returns the saved review immediately, including its ID, mark, comment, and review timestamp. [Feedback creation](../app/backend/main.py)

## Repeatable checks and results

Run the API regression tests from the fixed project root. The tests create their own temporary data directory.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

To demonstrate the before-and-after difference, resolve the test script and Python executable in the fixed checkout, then run that same test script from a checkout of the original code. The script loads the app from the current working directory.

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$test = (Resolve-Path .\tests\test_reported_regressions.py).Path
Push-Location 'C:\path\to\original-sucedre'
try { & $python $test -v } finally { Pop-Location }
```

The original version failed all nine API regression tests, with 12 assertion failures including the individual schedule cases. The fixed version passed all nine. The browser test reproduced the patient-switch failure on the original version and verified the reset on the fixed version.

The fixed build passed 12 Edge scenarios, including mobile navigation and the all-blocked visit screen. The broader retest covered all 36 API operations. The live evaluator processed 1,600 synthetic training marks, evaluated 27 candidates, and promoted a policy in the disposable database. These are software behavior checks using synthetic fixtures. [API regression suite](../tests/test_reported_regressions.py)
