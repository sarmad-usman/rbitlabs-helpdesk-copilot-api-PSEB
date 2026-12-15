# Runs the ORIGINAL suite and the FULL suite and saves the results in test_results\
# Usage (inside the activated virtual environment):  .\run_tests.ps1
$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force test_results | Out-Null

Write-Host "1/2 Original suite (tests/test_api.py)..."
python -m pytest tests/test_api.py -v 2>&1 | Out-File -Encoding utf8 test_results/pytest_original_suite.txt

Write-Host "2/2 Full suite (all tests)..."
python -m pytest -v --junitxml=test_results/junit_full_suite.xml 2>&1 | Out-File -Encoding utf8 test_results/pytest_full_suite.txt

Write-Host "`n--- original suite ---"; Get-Content test_results/pytest_original_suite.txt -Tail 4
Write-Host "`n--- full suite ---";     Get-Content test_results/pytest_full_suite.txt -Tail 4
