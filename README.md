# XChain Tech Ltd Technical Assessment

This repository contains the two coding tasks from the assessment plus the written Part 3 answer.

## Repository Layout

- [kyc_pipeline.py](kyc_pipeline.py) - KYC document extraction pipeline for images and PDFs.
- [test_kyc_pipeline.py](test_kyc_pipeline.py) - unit tests for the KYC flow.
- [part2_aml/generate_transactions.py](part2_aml/generate_transactions.py) - generates the mock AML dataset.
- [part2_aml/rules_engine.py](part2_aml/rules_engine.py) - rules-based AML monitoring engine.
- [part2_aml/test_rules_engine.py](part2_aml/test_rules_engine.py) - AML rules tests.
- [part2_aml/ml_bonus.py](part2_aml/ml_bonus.py) - bonus logistic regression classifier.
- [part2_aml/bonus_ml_writeup.md](part2_aml/bonus_ml_writeup.md) - short recommendation for the bonus task.
- [audit_trail.md](audit_trail.md) - Part 3 written answer.

## Setup

Python 3.10+ is recommended.

Create and activate a virtual environment, then install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install pytesseract pillow pymupdf scikit-learn pytest
```

The KYC pipeline also needs the Tesseract OCR engine installed on the machine. On Windows, the project will look for the standard Tesseract installation path and can also use the bundled `tessdata/eng.traineddata` folder.

## Part 1: KYC Extraction

Run the pipeline on a sample image or PDF:

```powershell
python kyc_pipeline.py sample_docs\sample_passport.png
```

The script prints a JSON object with these fields:

- full name
- date of birth
- document type
- document number
- expiry date
- issuing country

If a field cannot be read confidently, it is returned with `confidence: "low"` instead of failing silently.

## Part 2: AML Rules Engine

Generate the mock dataset, run the rules engine, and produce the alert file:

```powershell
cd part2_aml
python generate_transactions.py
python rules_engine.py
```

This writes:

- `transactions.csv` - generated fake transaction data
- `alerts.json` - rule-based alert output

To run the bonus ML comparison:

```powershell
python ml_bonus.py
```

This produces `ml_comparison.json` and prints a short comparison report showing how the classifier lines up against the deterministic rules.

## Design Decisions

The KYC flow is structured as load -> preprocess -> OCR -> parse -> assemble so each step stays testable and failure-tolerant. Fields are always returned in the same schema so downstream systems can consume the output consistently, even when OCR quality is poor.

The AML engine uses a small rule registry so new rules can be added as self-contained functions. That keeps the monitoring logic readable and makes the output easy for a compliance officer to review. The generated data intentionally includes examples that trigger each FATF-aligned rule.

The bonus ML classifier is intentionally secondary. It uses rule-labeled suspicious transactions as training labels and is meant to support triage and ranking, not replace auditable compliance controls.

## Known Limitations

- OCR quality still depends on image quality, document layout, and installed language data.
- The KYC parser is heuristic-based and works best on simple, generic ID layouts.
- The AML rules are intentionally lightweight and do not attempt a full production typology model.
- The bonus ML model is trained on synthetic data and should not be treated as production-ready.
- The repository currently stores the generated mock outputs in the working tree for convenience; they can be regenerated at any time from the included scripts.

## Part 3

The written answer for the audit trail question is in [audit_trail.md](audit_trail.md).
